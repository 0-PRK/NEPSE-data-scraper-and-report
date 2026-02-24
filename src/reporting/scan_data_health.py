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
import csv
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- Configuration ---
DIRS = {
    "gemini": r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\merolagani_data",
    "manual": r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\Mero Lagani floor sheet 1st pass"
}
OUTPUT_FILES = {
    "gemini": os.path.join(DATA_DIR, "merolagani_gemini_health.csv",
    "manual": os.path.join(DATA_DIR, "merolagani_manual_health.csv"
}

def process_file(filepath):
    """Calculates turnover, last SN, and row count for a file."""
    total_turnover = 0.0
    last_sn = 0
    row_count = 0
    
    if not os.path.exists(filepath):
        return None

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                row_count += 1
                
                # Calculate turnover
                amt = row.get('Amount')
                if amt:
                    try:
                        total_turnover += float(amt.replace(',', ''))
                    except: pass
                
                # Find last SN
                sn = row.get('S.N.')
                if sn:
                    try:
                        val = int(sn.replace(',', ''))
                        if val > last_sn:
                            last_sn = val
                    except: pass
                    
        return {
            "total_turnover": total_turnover,
            "last_sn": last_sn,
            "actual_rows": row_count
        }
    except Exception as e:
        return None

def analyze_source(source_key, num_workers):
    directory = DIRS[source_key]
    output_path = OUTPUT_FILES[source_key]
    
    files = [f for f in os.listdir(directory) if f.endswith(".csv")]
    results = []
    
    print(f"Analyzing {len(files)} files for {source_key} with {num_workers} workers...")
    
    with ThreadPoolExecutor(max_workers=num_workers) as executor:
        future_to_file = {executor.submit(process_file, os.path.join(directory, f)): f for f in files}
        for future in as_completed(future_to_file):
            fname = future_to_file[future]
            data = future.result()
            if data:
                date_str = fname.replace("floorsheet_", "").replace(".csv", "")
                results.append([date_str, data['total_turnover'], data['last_sn'], data['actual_rows']])

    results.sort(key=lambda x: x[0], reverse=True)
    
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Total_Turnover", "Last_SN", "Actual_Rows"])
        writer.writerows(results)
    
    print(f"Saved health report to {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze trade data health for different sources.")
    parser.add_argument("--workers", type=int, default=20, help="Number of worker threads to use.")
    args = parser.parse_args()

    for key in DIRS.keys():
        analyze_source(key, args.workers)


