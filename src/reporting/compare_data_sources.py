import os
import os
import sys

# --- Dynamic Path Resolution ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

for d in [DATA_DIR, REPORTS_DIR, LOGS_DIR]:
    os.makedirs(d, exist_ok=True)
import re
import csv
import logging
from datetime import datetime
from collections import defaultdict

# --- Configuration ---
LOG_FILE = os.path.join(LOGS_DIR, "compare_data_sources.log")
RESULT_FILE = "data_comparison_results.txt"
DIR_MEROLAGANI_GEMINI = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\merolagani_data"
DIR_MEROLAGANI_MANUAL = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\Mero Lagani floor sheet 1st pass"
DIR_SHARESANSAR = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\sharesansar_daily_prices"
FILE_SHARESANSAR_INDEX = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\nepse_index_history.csv"

SOURCE_NAMES = {
    "merolagani_gemini": DIR_MEROLAGANI_GEMINI,
    "merolagani_manual": DIR_MEROLAGANI_MANUAL,
    "sharesansar_daily": DIR_SHARESANSAR,
}

DATE_REGEX = re.compile(r'(\d{4}-\d{1,2}-\d{1,2})')

# --- Setup Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)

def extract_date_from_filename(filename):
    """Extracts a date from a filename using regex."""
    match = DATE_REGEX.search(filename)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y-%m-%d").date()
        except ValueError:
            return None
    return None

def get_dates_from_dir(directory):
    """Gets a set of dates from filenames in a directory."""
    dates = set()
    if not os.path.exists(directory):
        logging.warning(f"Directory not found: {directory}")
        return dates
    for filename in os.listdir(directory):
        date = extract_date_from_filename(filename)
        if date:
            dates.add(date)
    return dates

def get_dates_from_csv(filepath):
    """Gets a set of dates from a CSV file."""
    dates = set()
    if not os.path.exists(filepath):
        logging.warning(f"File not found: {filepath}")
        return dates
    
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader)
        # Assuming "Date" is one of the columns
        try:
            date_idx = header.index("Date")
        except ValueError:
            logging.error(f"'Date' column not found in {filepath}")
            return dates

        for row in reader:
            if row:
                try:
                    date_str = row[date_idx]
                    dates.add(datetime.strptime(date_str, "%Y-%m-%d").date())
                except ValueError:
                    continue
    return dates

def compare_missing_dates(results_file):
    """Compares file presence for each date across all sources."""
    logging.info("--- Starting Date Presence Comparison ---")
    results_file.write("--- Date Presence Comparison ---\n")
    
    source_dates = {name: get_dates_from_dir(path) for name, path in SOURCE_NAMES.items()}
    # Add the single file source
    source_dates["sharesansar_index"] = get_dates_from_csv(FILE_SHARESANSAR_INDEX)
    
    all_dates = set()
    for dates in source_dates.values():
        all_dates.update(dates)
        
    if not all_dates:
        logging.info("No date-stamped files found in any directory.")
        results_file.write("No date-stamped files found in any directory.\n")
        return

    sorted_dates = sorted(list(all_dates), reverse=True)
    
    for date in sorted_dates:
        present_in = [name for name, dates in source_dates.items() if date in dates]
        missing_in = [name for name, dates in source_dates.items() if date not in dates]
        
        if missing_in:
            date_str = date.strftime('%Y-%m-%d')
            present_str = ", ".join(present_in) if present_in else "None"
            missing_str = ", ".join(missing_in)
            results_file.write(f"{date_str} | Present in: [{present_str}] | Missing in: [{missing_str}]\n")

    logging.info("--- Date Presence Comparison Finished ---")
    results_file.write("\n--- Date Presence Comparison Finished ---\n\n")


def compare_floorsheet_trades(results_file):
    """Compares transaction numbers for common dates in the two floorsheet directories."""
    logging.info("--- Starting Floorsheet Trade Comparison ---")
    results_file.write("--- Floorsheet Trade Comparison ---\n")

    gemini_dates = get_dates_from_dir(DIR_MEROLAGANI_GEMINI)
    manual_dates = get_dates_from_dir(DIR_MEROLAGANI_MANUAL)
    
    common_dates = sorted(list(gemini_dates.intersection(manual_dates)), reverse=True)
    
    if not common_dates:
        logging.info("No common dates found between the two floorsheet directories to compare.")
        results_file.write("No common dates found to compare.\n")
        return

    for date in common_dates:
        date_str = date.strftime('%Y-%m-%d')
        gemini_filename = os.path.join(DIR_MEROLAGANI_GEMINI, f"floorsheet_{date_str}.csv")
        manual_filename = os.path.join(DIR_MEROLAGANI_MANUAL, f"floorsheet_{date_str}.csv")

        try:
            with open(gemini_filename, 'r', encoding='utf-8') as f_gemini, open(manual_filename, 'r', encoding='utf-8') as f_manual:
                reader_gemini = csv.reader(f_gemini)
                reader_manual = csv.reader(f_manual)
                
                header_gemini = next(reader_gemini)
                header_manual = next(reader_manual)
                
                # Find 'Transact. No.' column index dynamically
                try:
                    transact_no_idx_gemini = header_gemini.index('Transact. No.')
                    transact_no_idx_manual = header_manual.index('Transact. No.')
                except ValueError:
                    logging.warning(f"'Transact. No.' column not found in headers for {date_str}. Skipping.")
                    continue

                gemini_transactions = {row[transact_no_idx_gemini] for row in reader_gemini if row}
                manual_transactions = {row[transact_no_idx_manual] for row in reader_manual if row}

                missing_in_manual = gemini_transactions - manual_transactions
                missing_in_gemini = manual_transactions - gemini_transactions

                if missing_in_manual or missing_in_gemini:
                    results_file.write(f"\n--- Mismatch found for {date_str} ---\n")
                    if missing_in_manual:
                        results_file.write(f"  > {len(missing_in_manual)} transactions in 'merolagani_gemini' are MISSING from 'merolagani_manual'\n")
                    if missing_in_gemini:
                        results_file.write(f"  > {len(missing_in_gemini)} transactions in 'merolagani_manual' are MISSING from 'merolagani_gemini'\n")
        
        except FileNotFoundError as e:
            logging.error(f"Error processing {date_str}: Could not find file {e.filename}")
        except Exception as e:
            logging.error(f"An error occurred while processing {date_str}: {e}")

    logging.info("--- Floorsheet Trade Comparison Finished ---")
    results_file.write("\n--- Floorsheet Trade Comparison Finished ---\n")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Compare data from different sources.")
    parser.add_argument(
        "--task", 
        choices=['date_check', 'trade_check', 'all'], 
        default='all', 
        help="Specify the task to run: 'date_check' for missing dates, 'trade_check' for floorsheet comparison, or 'all'."
    )
    args = parser.parse_args()

    with open(RESULT_FILE, 'w') as f:
        if args.task in ['date_check', 'all']:
            compare_missing_dates(f)
        
        if args.task in ['trade_check', 'all']:
            compare_floorsheet_trades(f)
    
    logging.info(f"Comparison finished. Results saved to {RESULT_FILE}")
    logging.info(f"Detailed logs saved to {LOG_FILE}")


