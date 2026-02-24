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
import argparse
import json
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Configuration
URL = "https://www.nepalstock.com/floor-sheet"
API_URL = "https://www.nepalstock.com/api/nots/nepse-data/floorsheet"
OUTPUT_DIR = os.path.join(DATA_DIR, "nepse_official"

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("scraper_nepse_official_fast.log"),
        logging.StreamHandler()
    ]
)

AUTH_CACHE_FILE = "nepse_auth.json"

def get_auth_headers(force_refresh=False):
    """Uses Selenium to get the necessary headers for NEPSE API, or loads from cache."""
    if not force_refresh and os.path.exists(AUTH_CACHE_FILE):
        # Check if cache is fresh (e.g., less than 30 minutes old)
        if time.time() - os.path.getmtime(AUTH_CACHE_FILE) < 1800:
            try:
                with open(AUTH_CACHE_FILE, 'r') as f:
                    cached_headers = json.load(f)
                logging.info("Using cached auth headers.")
                return cached_headers
            except:
                pass

    chrome_options = Options()
    # Headless mode often triggers bot detection on NEPSE
    # chrome_options.add_argument("--headless")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)
    
    logging.info("Starting browser to capture auth headers (non-headless)...")
    driver = webdriver.Chrome(options=chrome_options)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Origin": "https://www.nepalstock.com",
        "Referer": "https://www.nepalstock.com/floor-sheet"
    }
    
    try:
        driver.get(URL)
        # Wait for the main box to load
        WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.CLASS_NAME, "box__heading")))
        
        # Give it a moment to stabilize and set local storage
        time.sleep(5)
        
        # Get cookies
        cookies = driver.get_cookies()
        cookie_str = "; ".join([f"{c['name']}={c['value']}" for c in cookies])
        headers["Cookie"] = cookie_str
        
        # Capture tokens from local storage
        storage_data = driver.execute_script("return window.localStorage;")
        
        auth_token = storage_data.get('accessToken')
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
            logging.info("Found Authorization token.")
        
        device_id = storage_data.get('deviceid')
        if device_id:
            headers["Deviceid"] = device_id
            logging.info(f"Found Deviceid: {device_id}")

        # Save to cache
        with open(AUTH_CACHE_FILE, 'w') as f:
            json.dump(headers, f)
        logging.info(f"Auth headers cached to {AUTH_CACHE_FILE}")

    finally:
        driver.quit()
        
    return headers

def scrape_api(headers, target_date, retry_on_401=True):
    all_rows = []
    page = 0
    size = 500
    
    session = requests.Session()
    session.headers.update(headers)
    
    logging.info(f"Starting API scrape for {target_date}...")
    
    while True:
        params = {
            "page": page,
            "size": size,
            "sort": "contractId,desc"
        }
        
        try:
            response = session.get(API_URL, params=params, timeout=30, verify=False)
            
            if response.status_code == 401 and retry_on_401:
                logging.warning("Received 401 Unauthorized. Refreshing headers and retrying...")
                new_headers = get_auth_headers(force_refresh=True)
                return scrape_api(new_headers, target_date, retry_on_401=False)

            if response.status_code != 200:
                logging.error(f"API Error: {response.status_code} - {response.text[:200]}")
                break
                
            data = response.json()
            # The structure is usually {'content': [...], 'totalPages': X, 'totalElements': Y}
            content = data.get('content', [])
            if not content:
                logging.info("No more data from API.")
                break
                
            for item in content:
                # Map API fields to our CSV format
                # Typical NEPSE API fields: contractId, stockSymbol, buyerBroker, sellerBroker, contractQuantity, contractRate, contractAmount
                row = [
                    item.get('id', ''), # Or some sequence number
                    item.get('contractId', ''),
                    item.get('stockSymbol', ''),
                    item.get('buyerMemberId', ''),
                    item.get('sellerMemberId', ''),
                    item.get('contractQuantity', ''),
                    item.get('contractRate', ''),
                    item.get('contractAmount', '')
                ]
                all_rows.append(row)
            
            logging.info(f"Fetched page {page+1}. Total rows: {len(all_rows)}")
            
            if len(content) < size:
                logging.info("Last page reached.")
                break
                
            page += 1
            time.sleep(0.5) # Be nice to the API
            
        except Exception as e:
            logging.error(f"Error fetching page {page}: {e}")
            break
            
    return all_rows

def main():
    parser = argparse.ArgumentParser(description="Fast Official NEPSE Floorsheet Scraper")
    parser.add_argument("--date", type=str, default=datetime.now().strftime("%Y-%m-%d"), help="Date to scrape (YYYY-MM-DD)")
    args = parser.parse_args()

    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    headers = get_auth_headers()
    data = scrape_api(headers, args.date)
    
    if data:
        filename = os.path.join(OUTPUT_DIR, f"floorsheet_{args.date}.csv")
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            headers_csv = ["SN", "Contract No.", "Stock Symbol", "Buyer", "Seller", "Quantity", "Rate", "Amount"]
            writer.writerow(headers_csv)
            writer.writerows(data)
        logging.info(f"✅ Successfully saved {len(data)} rows to {filename}")
    else:
        logging.warning(f"❌ No data collected for {args.date}")

if __name__ == "__main__":
    main()


