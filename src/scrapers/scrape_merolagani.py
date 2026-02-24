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
import time
import csv
import logging
import requests
import re
import argparse
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --- Configuration ---
DEFAULT_START_DATE = "2023-02-16"
DEFAULT_END_DATE = "2023-02-16"
OUTPUT_DIR = os.path.join(DATA_DIR, "merolagani_data"
URL = "https://merolagani.com/Floorsheet.aspx"
DEFAULT_MAX_WORKERS = 8
MAX_RETRIES = 5

# --- Setup Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s',
    handlers=[
        logging.FileHandler("scraper_merolagani.log"),
        logging.StreamHandler()
    ]
)

def get_session():
    """Creates a requests session with retry logic."""
    session = requests.Session()
    retry = Retry(
        total=MAX_RETRIES,
        backoff_factor=3,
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

def get_form_payload(soup, exclude_buttons=True):
    """Extracts all input fields from the form to maintain ASP.NET state."""
    payload = {}
    for input_tag in soup.find_all(['input', 'select']):
        name = input_tag.get('name')
        if not name: continue
        
        type_attr = input_tag.get('type', '').lower()
        if exclude_buttons and type_attr in ['submit', 'button', 'image']:
            continue

        if input_tag.name == 'input':
            payload[name] = input_tag.get('value', '')
        elif input_tag.name == 'select':
            selected = input_tag.find('option', selected=True)
            if not selected: selected = input_tag.find('option')
            if selected: payload[name] = selected.get('value', '')
    return payload

def parse_total_records(soup):
    """Extracts total records count from the pager text."""
    pager_text = soup.find('span', {'id': re.compile(r'PagerControl.*litRecords')})
    if pager_text:
        match = re.search(r'of (\d+) records', pager_text.get_text())
        if match:
            return int(match.group(1).replace(',', ''))
    return 0

def scrape_date(date_str):
    """Worker function to scrape a single date completely."""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return f"❌ {date_str}: Invalid date format."
    
    filename = os.path.join(OUTPUT_DIR, f"floorsheet_{date_str}.csv")
    session = get_session()
    formatted_date = dt.strftime("%m/%d/%Y")
    
    try:
        # Step 1: Initial search
        logging.info(f"🔍 [{date_str}] Initializing search...")
        res = session.get(URL, timeout=60)
        res.raise_for_status()
        soup = BeautifulSoup(res.content, 'html.parser')
        
        # For initial search, we simulate clicking the search button
        payload = get_form_payload(soup, exclude_buttons=True)
        payload.update({
            'ctl00$ContentPlaceHolder1$txtFloorsheetDateFilter': formatted_date,
            '__EVENTTARGET': 'ctl00$ContentPlaceHolder1$lbtnSearchFloorsheet',
            '__EVENTARGUMENT': ''
        })
        
        res = session.post(URL, data=payload, timeout=60)
        res.raise_for_status()
        soup = BeautifulSoup(res.content, 'html.parser')
        
        total_records = parse_total_records(soup)
        if total_records == 0:
            logging.info(f"❓ [{date_str}] total_records is 0, checking for table...")
            table = soup.find('table', {'class': 'table-bordered'})
            if not table or "No records found" in table.text:
                with open(f"debug_{date_str}.html", "w", encoding='utf-8') as f:
                    f.write(soup.prettify())
                return f"⚠️  {date_str}: No data found on server (check debug_{date_str}.html)."
            
            rows_on_page = table.find_all('tr')[1:]
            total_records = len(rows_on_page)
            logging.info(f"📊 [{date_str}] Found {total_records} records on first page (no pager).")

        logging.info(f"📥 [{date_str}] Downloading {total_records} records...")
        
        all_rows = []
        page_num = 1
        seen_keys = set()
        
        while True:
            table = soup.find('table', {'class': 'table-bordered'})
            if not table:
                logging.warning(f"⚠️  [{date_str}] Table missing at page {page_num}. Ending collection.")
                with open(f"debug_{date_str}_P{page_num}.html", "w", encoding='utf-8') as f:
                    f.write(soup.prettify())
                break

            rows = table.find_all('tr')[1:]
            page_rows_collected = 0
            for tr in rows:
                cols = tr.find_all('td')
                if len(cols) < 8: continue
                row_data = [c.get_text(strip=True).replace(',', '') for c in cols]
                # Composite key for deduplication
                key = tuple(row_data) 
                if key in seen_keys: continue
                seen_keys.add(key)
                all_rows.append(row_data)
                page_rows_collected += 1
            
            if page_rows_collected > 0:
                logging.info(f"⏳ [{date_str}] {len(all_rows)}/{total_records} (P{page_num}, +{page_rows_collected}, SN: {all_rows[-page_rows_collected][0]} to {all_rows[-1][0]})")
            else:
                logging.warning(f"⚠️  [{date_str}] No new rows on page {page_num}.")

            if len(all_rows) >= total_records:
                break
                
            next_link = soup.find('a', {'title': 'Next Page'})
            if not next_link:
                # Fallback to finding page number link
                next_link = soup.find('a', {'title': f'Page {page_num + 1}'})
                if not next_link:
                    logging.info(f"🏁 [{date_str}] No more pages found.")
                    break
            
            onclick = next_link.get('onclick', '')
            match = re.search(r'changePageIndex\([\'"](\d+)[\'"]?,\s*[\'"]([^\'"]+)[\'"]?,\s*[\'"]([^\'"]+)[\'"]?\)', onclick)
            if not match: 
                logging.warning(f"⚠️ [{date_str}] Could not parse changePageIndex from onclick: {onclick}")
                break
            
            target_page_val = match.group(1)
            h_id = match.group(2)
            b_id = match.group(3)
            
            # Find actual names for these IDs
            h_input = soup.find(id=h_id)
            b_input = soup.find(id=b_id)
            h_name = h_input.get('name') if h_input else h_id.replace('_', '$')
            b_name = b_input.get('name') if b_input else b_id.replace('_', '$')
            
            payload = get_form_payload(soup, exclude_buttons=True)
            payload[h_name] = target_page_val
            payload[b_name] = '' # The paging button click
            payload['ctl00$ContentPlaceHolder1$txtFloorsheetDateFilter'] = formatted_date
            # Some ASP.NET pagers prefer __EVENTTARGET being empty when a button is clicked
            payload['__EVENTTARGET'] = ''
            payload['__EVENTARGUMENT'] = ''
            
            time.sleep(1.0)
            res = session.post(URL, data=payload, timeout=60)
            res.raise_for_status()
            soup = BeautifulSoup(res.content, 'html.parser')
            page_num += 1

        if all_rows:
            # Sort by S.N. to ensure order
            try:
                all_rows.sort(key=lambda x: int(x[0]))
            except:
                pass
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["S.N.", "Transact. No.", "Symbol", "Buyer", "Seller", "Quantity", "Rate", "Amount"])
                writer.writerows(all_rows)
            return f"✅ {date_str}: Saved {len(all_rows)} records."
        return f"❌ {date_str}: No data collected."

    except Exception as e:
        return f"❌ {date_str}: Failed ({str(e)[:100]})"

def main():
    parser = argparse.ArgumentParser(description="MeroLagani Floorsheet Scraper")
    parser.add_argument("--start", type=str, default=DEFAULT_START_DATE)
    parser.add_argument("--end", type=str, default=DEFAULT_END_DATE)
    parser.add_argument("--workers", type=int, default=DEFAULT_MAX_WORKERS)
    args = parser.parse_args()

    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        
    start_dt = datetime.strptime(args.start, "%Y-%m-%d")
    end_dt = datetime.strptime(args.end, "%Y-%m-%d")
    dates = []
    curr = start_dt
    while curr <= end_dt:
        dates.append(curr.strftime("%Y-%m-%d"))
        curr += timedelta(days=1)

    logging.info(f"🚀 Scraper started for {len(dates)} dates.")
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        future_to_date = {executor.submit(scrape_date, d): d for d in dates}
        for future in as_completed(future_to_date):
            logging.info(future.result())

if __name__ == "__main__":
    main()


