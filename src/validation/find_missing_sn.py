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
    "gemini": os.path.join(DATA_DIR, "gemini_missing_trades.csv",
    "manual": os.path.join(DATA_DIR, "manual_missing_trades.csv"
}

def find_missing_in_file(filepath):
    """Identifies missing SNs in a file sequence."""
    sns = set()
    date_str = os.path.basename(filepath).replace("floorsheet_", "").replace(".csv", "")
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                sn_str = row.get('S.N.')
                if sn_str:
                    try:
                        sns.add(int(sn_str.replace(',', '')))
                    except: pass
        
        if not sns:
            return None
            
        max_sn = max(sns)
        expected = set(range(1, max_sn + 1))
        missing = sorted(list(expected - sns))
        
        if missing:
            # List every single missing SN
            missing_str = ",".join(map(str, missing))
            return [date_str, max_sn, len(sns), len(missing), missing_str]
            
    except:
        return None
    return None

def analyze_source(source_key, num_workers):
    directory = DIRS[source_key]
    output_path = OUTPUT_FILES[source_key]
    
    files = [os.path.join(directory, f) for f in os.listdir(directory) if f.endswith(".csv")]
    print(f"Scanning {source_key} for sequence gaps with {num_workers} workers...")
    
    missing_report = []
    
    with ThreadPoolExecutor(max_workers=num_workers) as executor:
        futures = [executor.submit(find_missing_in_file, f) for f in files]
        for future in as_completed(futures):
            res = future.result()
            if res:
                missing_report.append(res)

    missing_report.sort(key=lambda x: x[0], reverse=True)
    
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Last_SN", "Actual_Count", "Missing_Count", "Missing_List"])
        writer.writerows(missing_report)
        
    print(f"Source-specific report saved to {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Find missing serial numbers in trade data.")
    parser.add_argument("--workers", type=int, default=20, help="Number of worker threads to use.")
    args = parser.parse_args()

    for key in DIRS.keys():
        analyze_source(key, args.workers)


