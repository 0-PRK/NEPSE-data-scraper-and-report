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
import shutil
import re

# --- Configuration ---
SOURCE_DIR = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\merolagani_data"
FAULTY_DIR = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\faulty_data\merolagani_gemini"

DATE_REGEX = re.compile(r'floorsheet_(\d{4}-\d{2}-\d{2})\.csv')

def validate_and_cleanup():
    if not os.path.exists(FAULTY_DIR):
        os.makedirs(FAULTY_DIR)
        
    files = [f for f in os.listdir(SOURCE_DIR) if f.endswith(".csv")]
    print(f"Validating {len(files)} files in {SOURCE_DIR}...")
    
    moved_count = 0
    
    for filename in files:
        match = DATE_REGEX.match(filename)
        if not match:
            continue
            
        file_date_str = match.group(1).replace("-", "") # YYYYMMDD
        filepath = os.path.join(SOURCE_DIR, filename)
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                first_row = next(reader, None)
                
                if first_row:
                    tn = first_row.get('Transact. No.')
                    if tn:
                        actual_trade_date = tn[:8] # YYYYMMDD
                        
                        if actual_trade_date != file_date_str:
                            print(f"  [FAULTY] {filename} contains trades from {actual_trade_date}. Moving...")
                            shutil.move(filepath, os.path.join(FAULTY_DIR, filename))
                            moved_count += 1
                else:
                    # Empty file - usually fine to keep or investigate, but let's just log it
                    pass
                    
        except Exception as e:
            print(f"  [ERROR] Could not process {filename}: {e}")

    print(f"\nCleanup complete. Moved {moved_count} faulty files to {FAULTY_DIR}")

if __name__ == "__main__":
    validate_and_cleanup()


