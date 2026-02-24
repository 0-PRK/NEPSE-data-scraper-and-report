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
DEFAULT_START_DATE = datetime.now().strftime("%Y-%m-%d")
# DEFAULT_START_DATE = "2024-10-8"
# DEFAULT_END_DATE = "2024-10-8"
DEFAULT_END_DATE = datetime.now().strftime("%Y-%m-%d")
OUTPUT_DIR = os.path.join(DATA_DIR, "sharesansar_daily_prices"
BASE_URL = "https://www.sharesansar.com/today-share-price"
AJAX_URL = "https://www.sharesansar.com/ajaxtodayshareprice"
DEFAULT_MAX_WORKERS = 10
MAX_RETRIES = 5

# --- Setup Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("dailyprice_scraper.log"),
        logging.StreamHandler()
    ]
)

def get_session():
    """Creates a requests session with retry logic."""
    session = requests.Session()
    retry = Retry(
        total=MAX_RETRIES,
        backoff_factor=1,
        status_forcelist=[500, 502, 503, 504]
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
        'Referer': BASE_URL,
        'Origin': 'https://www.sharesansar.com',
        'X-Requested-With': 'XMLHttpRequest',
        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'
    })
    return session

def get_csrf_token(session, url):
    """Fetches the CSRF token from the main page."""
    try:
        res = session.get(url, timeout=30)
        res.raise_for_status()
        soup = BeautifulSoup(res.content, 'html.parser')
        token = soup.find('input', {'name': '_token'})
        if token:
            return token.get('value')
        logging.error("Could not find CSRF token on the page.")
    except requests.exceptions.RequestException as e:
        logging.error(f"Failed to fetch initial page for CSRF token: {e}")
    return None

def scrape_date(date_str, session, token):
    """Worker function to scrape a single date."""
    if not token:
        return f"❌ {date_str}: No CSRF token provided."

    filename = os.path.join(OUTPUT_DIR, f"daily_price_{date_str}.csv")
    if os.path.exists(filename) and os.path.getsize(filename) > 50: # Basic validation
        return f"✅ {date_str}: Already exists. Skipped."

    logging.info(f"📥 [{date_str}] Downloading...")

    payload = {
        '_token': token,
        'date': date_str,
        'sector': 'all_sec',
        'view': ''
    }

    try:
        res = session.post(AJAX_URL, data=payload, timeout=60)
        res.raise_for_status()
        
        soup = BeautifulSoup(res.content, 'html.parser')
        table = soup.find('table', {'id': 'headFixed'})

        if not table:
            # Check for "no data" message
            if "No data available" in res.text or "No Data Available" in res.text:
                 return f"⚠️  {date_str}: No data found on server."
            else:
                logging.warning(f"[{date_str}] Table with id 'headFixed' not found. Might be a holiday.")
                return f"❓ {date_str}: No table found."

        # Get headers
        headers = [th.text.strip() for th in table.find('thead').find_all('th')]
        
        all_rows = []
        rows = table.find('tbody').find_all('tr')

        if not rows:
            return f"⚠️  {date_str}: No rows found in the table."

        for tr in rows:
            cols = [td.get_text(strip=True).replace(',', '') for td in tr.find_all('td')]
            if len(cols) == len(headers):
                 all_rows.append(cols)

        if all_rows:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(all_rows)
            return f"✅ {date_str}: Saved {len(all_rows)} records."
        else:
            return f"⚠️  {date_str}: Collected 0 rows."

    except requests.exceptions.RequestException as e:
        return f"❌ {date_str}: Network failed ({str(e)[:100]})"
    except Exception as e:
        return f"❌ {date_str}: An unexpected error occurred ({str(e)[:100]})"

def main():
    parser = argparse.ArgumentParser(description="ShareSansar Daily Price Scraper")
    parser.add_argument("--start", type=str, default=DEFAULT_START_DATE, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", type=str, default=DEFAULT_END_DATE, help="End date (YYYY-MM-DD)")
    parser.add_argument("--dates", type=str, help="Comma-separated list of specific dates to scrape (YYYY-MM-DD)")
    parser.add_argument("--workers", type=int, default=DEFAULT_MAX_WORKERS, help="Max workers for threading")
    parser.add_argument("--reverse", action="store_false", help="Scrape from oldest to newest (default is newest to oldest)")
    
    args = parser.parse_args()

    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    if args.dates:
        dates = [d.strip() for d in args.dates.split(',')]
        logging.info(f"🚀 Starting Scraper for {len(dates)} specific dates.")
    else:
        # Prepare date list
        start_dt = datetime.strptime(args.start, "%Y-%m-%d")
        end_dt = datetime.strptime(args.end, "%Y-%m-%d")
        if start_dt > end_dt:
            start_dt, end_dt = end_dt, start_dt
        
        dates = []
        curr = start_dt
        while curr <= end_dt:
            dates.append(curr.strftime("%Y-%m-%d"))
            curr += timedelta(days=1)
        
        if args.reverse:
            dates.reverse()

        logging.info(f"🚀 Starting Scraper for {len(dates)} days ({dates[0]} to {dates[-1]}) with {args.workers} threads.")

    session = get_session()
    token = get_csrf_token(session, BASE_URL)

    if not token:
        logging.critical("Failed to get CSRF token. Aborting.")
        return

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        future_to_date = {executor.submit(scrape_date, d, session, token): d for d in dates}
        for future in as_completed(future_to_date):
            result = future.result()
            logging.info(result)

if __name__ == "__main__":
    main()


