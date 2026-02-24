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
import logging
import requests
import re
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --- Configuration ---
START_DATE = "2014-05-05"
END_DATE = datetime.now().strftime("%Y-%m-%d")
DATA_DIR = os.path.join(DATA_DIR, "merolagani_data"
URL = "https://merolagani.com/Floorsheet.aspx"
MAX_WORKERS = 20  # Higher concurrency for validation since we only do 1 request per date

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',
    handlers=[
        logging.FileHandler("validation_report.log", mode='w', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

def get_session():
    """Creates a robust session similar to the scraper."""
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[500, 502, 503, 504]
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
        'Referer': URL,
        'Origin': 'https://merolagani.com'
    })
    return session

def get_remote_count(date_str):
    """Fetches the total record count from Merolagani for a specific date."""
    session = get_session()
    formatted_date = datetime.strptime(date_str, "%Y-%m-%d").strftime("%m/%d/%Y")

    try:
        # 1. Load Page for ViewState
        res = session.get(URL, timeout=30)
        if res.status_code != 200: return -1
        soup = BeautifulSoup(res.content, 'html.parser')

        # 2. Extract Hidden Fields
        payload = {}
        for name in ['__VIEWSTATE', '__VIEWSTATEGENERATOR', '__EVENTVALIDATION', '__EVENTTARGET', '__EVENTARGUMENT']:
            element = soup.find('input', {'name': name})
            if element:
                payload[name] = element.get('value', '')

        # 3. Post Search
        payload.update({
            'ctl00$ContentPlaceHolder1$txtFloorsheetDateFilter': formatted_date,
            'ctl00$ContentPlaceHolder1$lbtnSearchFloorsheet': 'Search'
        })

        res = session.post(URL, data=payload, timeout=30)
        if res.status_code != 200: return -1
        soup = BeautifulSoup(res.content, 'html.parser')

        # 4. Extract Count
        # Method A: Pager Text "Page 1 of 100, showing 1-500 of 45000 records"
        pager_text = soup.find('span', {'id': re.compile(r'PagerControl.*litRecords')})
        if pager_text:
            match = re.search(r'of (\d+) records', pager_text.get_text())
            if match:
                return int(match.group(1).replace(',', ''))
        
        # Method B: Table Rows (if small result set)
        table = soup.find('table', {'class': 'table-bordered'})
        if table:
            if "No records found" in table.text:
                return 0
            # Count rows excluding header
            return len(table.find_all('tr')) - 1
            
        return 0

    except Exception as e:
        return -1 # Error code

def count_local_lines(filepath):
    """Counts total lines in CSV (including header)."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return sum(1 for _ in f)
    except:
        return 0

def validate_date(date_str):
    """Worker function to validate a single date."""
    filepath = os.path.join(DATA_DIR, f"floorsheet_{date_str}.csv")
    exists = os.path.exists(filepath)
    
    local_lines = 0
    has_sn = False
    if exists:
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                header = next(reader)
                has_sn = "S.N." in header
                local_data_lines = sum(1 for _ in reader)
                local_lines = local_data_lines + 1
        except:
            local_lines = 0

    # Fetch remote truth
    remote_records = get_remote_count(date_str)

    # Analysis
    if remote_records == -1:
        return f"⚠️ {date_str}: Network Error (Remote check failed)"
    
    if exists:
        # Strict Check: Lines in file must be within +/- 50 of Total Records + 1 (Header)
        expected_lines = remote_records + 1
        diff = abs(local_lines - expected_lines)
        
        # S.N. check removed from strict requirements for historical data
        if diff <= 50:
            if diff == 0:
                return f"✅ {date_str}: Match ({local_lines} lines vs {remote_records} records)"
            else:
                return f"✅ {date_str}: Match with Tolerance (Diff: {local_lines - expected_lines})"
        else:
            return f"❌ {date_str}: MISMATCH > 50! Local Lines: {local_lines}, Expected: {expected_lines} (Diff: {local_lines - expected_lines})"
    else:
        if remote_count > 0:
            return f"🔥 {date_str}: MISSING DATA! Remote has {remote_count} records."
        else:
            return f"ZZ {date_str}: No Trading (Holiday/Weekend)" # 'ZZ' sorts it to bottom or ignore

def main():
    if not os.path.exists(DATA_DIR):
        print(f"Error: Directory {DATA_DIR} not found.")
        return

    print(f"--- NEPSE Data Validator ---")
    print(f"Range: {START_DATE} to {END_DATE}")
    print(f"Scanning {DATA_DIR}...")

    # Generate dates (excluding Fri/Sat)
    start = datetime.strptime(START_DATE, "%Y-%m-%d")
    end = datetime.strptime(END_DATE, "%Y-%m-%d")
    dates_to_check = []
    
    current = start
    while current <= end:
        if current.weekday() not in [4, 5]: # Skip Fri, Sat
            dates_to_check.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)

    # Reverse order: Latest first!
    dates_to_check.reverse()

    print(f"Checking {len(dates_to_check)} business days with {MAX_WORKERS} workers...")
    print("This may take a few minutes. Check 'validation_report.log' for details.\n")

    missing_count = 0
    mismatch_count = 0
    verified_count = 0
    
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_date = {executor.submit(validate_date, d): d for d in dates_to_check}
        
        for i, future in enumerate(as_completed(future_to_date)):
            date_str = future_to_date[future]
            try:
                result = future.result()
                
                # Console feedback for issues only, or progress
                if "❌" in result:
                    logging.error(result)
                    mismatch_count += 1
                elif "🔥" in result:
                    logging.warning(result)
                    missing_count += 1
                elif "✅" in result:
                    verified_count += 1
                    # logging.info(result) # Optional: Uncomment to log matches
                
                # Progress bar (Console)
                if i % 10 == 0:
                    print(f"\rProgress: {i}/{len(dates_to_check)} (Verified: {verified_count}, Mismatches: {mismatch_count}, Missing: {missing_count})", end="")

                # Progress Log (File - every 50)
                if i > 0 and i % 50 == 0:
                    logging.info(f"--- PROGRESS: {i}/{len(dates_to_check)} Checked | Verified: {verified_count} | Mismatches: {mismatch_count} | Missing: {missing_count} ---")

            except Exception as e:
                logging.error(f"Error processing {date_str}: {e}")

    print("\n\n--- Final Summary ---")
    print(f"Total Checked: {len(dates_to_check)}")
    print(f"✅ Verified Matches: {verified_count}")
    print(f"❌ Data Mismatches: {mismatch_count}")
    print(f"🔥 Totally Missing Days: {missing_count}")
    print(f"See 'validation_report.log' for the full list of errors.")

if __name__ == "__main__":
    main()


