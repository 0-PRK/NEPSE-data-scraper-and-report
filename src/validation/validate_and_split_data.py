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
import re
import shutil
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- Configuration ---
MEROLAGANI_DIR = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\merolagani_data"
FAULTY_DIR = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\faulty_data\merolagani_gemini"
DATE_REGEX = re.compile(r'floorsheet_(\d{4}-\d{2}-\d{2})\.csv')

def decode_trade_date(tn, filename_date):
    """
    Decodes the date from TN. 
    Handles special case: 20230200 -> 2023-02-16
    """
    if not tn or len(tn) < 8:
        return None
    
    date_part = tn[:8]
    if date_part == "20230200" and filename_date == "2023-02-16":
        return "2023-02-16"
    
    try:
        # Standard YYYYMMDD
        return f"{date_part[:4]}-{date_part[4:6]}-{date_part[6:8]}"
    except:
        return None

def process_file(source_path, filename):
    match = DATE_REGEX.match(filename)
    if not match: return None
    
    file_date = match.group(1)
    filepath = os.path.join(source_path, filename)
    
    correct_trades = []
    misplaced_trades = [] # List of (actual_date, row_data)
    headers = []
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames
            for row in reader:
                actual_date = decode_trade_date(row.get('Transact. No.'), file_date)
                if actual_date == file_date:
                    correct_trades.append(row)
                else:
                    misplaced_trades.append((actual_date, row))
    except Exception as e:
        return {"error": f"{filename}: {e}"}

    return {
        "filename": filename,
        "file_date": file_date,
        "correct_trades": correct_trades,
        "misplaced_trades": misplaced_trades,
        "headers": headers
    }

def main():
    if not os.path.exists(FAULTY_DIR): os.makedirs(FAULTY_DIR)
    
    all_files = []
    for d in [MEROLAGANI_DIR, FAULTY_DIR]:
        if os.path.exists(d):
            for f in os.listdir(d):
                if f.endswith(".csv"):
                    all_files.append((d, f))
    
    print(f"📦 Scanning {len(all_files)} files for misplaced trades...")
    
    master_trades = defaultdict(list) # date -> list of rows
    headers_map = {}
    
    completed = 0
    with ThreadPoolExecutor(max_workers=25) as executor:
        futures = [executor.submit(process_file, t[0], t[1]) for t in all_files]
        for future in as_completed(futures):
            res = future.result()
            completed += 1
            if completed % 100 == 0: print(f"  Processed {completed}/{len(all_files)} files...")
            
            if not res or "error" in res: continue
            
            # Store correct trades
            if res["correct_trades"]:
                master_trades[res["file_date"]].extend(res["correct_trades"])
                headers_map[res["file_date"]] = res["headers"]
            
            # Store misplaced trades in their actual date bucket
            for actual_date, row in res["misplaced_trades"]:
                if actual_date:
                    master_trades[actual_date].append(row)

    print(f"✨ Redistributing trades across {len(master_trades)} dates...")
    
    # Final Write Phase
    for date_str, trades in master_trades.items():
        # Re-sort and clean up SN
        # Try to use existing headers or default
        headers = headers_map.get(date_str, ["S.N.", "Transact. No.", "Symbol", "Buyer", "Seller", "Quantity", "Rate", "Amount"])
        
        # Deduplicate trades by Transact. No.
        unique_trades = {}
        for t in trades:
            tn = t.get("Transact. No.")
            if tn: unique_trades[tn] = t
        
        sorted_trades = sorted(unique_trades.values(), key=lambda x: x.get("Transact. No.", ""))
        for i, row in enumerate(sorted_trades, 1):
            row["S.N."] = str(i)
            
        target_file = os.path.join(MEROLAGANI_DIR, f"floorsheet_{date_str}.csv")
        with open(target_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(sorted_trades)

    print("✅ Data validation and redistribution complete.")

if __name__ == "__main__":
    main()


