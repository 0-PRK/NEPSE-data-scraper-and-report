import os
import sys
import csv
import logging
import requests
import argparse
from bs4 import BeautifulSoup
from datetime import datetime

# --- Dynamic Path Resolution ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, \"data\")
REPORTS_DIR = os.path.join(BASE_DIR, \"reports\")
LOGS_DIR = os.path.join(BASE_DIR, \"logs\")

for d in [DATA_DIR, REPORTS_DIR, LOGS_DIR]:
    os.makedirs(d, exist_ok=True)

# --- Configuration ---
LOG_FILE = os.path.join(LOGS_DIR, \"scrape_index_history.log\")
RESULT_FILE = os.path.join(DATA_DIR, \"nepse_index_history.csv\")
BASE_URL = \"https://www.sharesansar.com/index-history-data\"
AJAX_URL = \"https://www.sharesansar.com/index-history-data\"
DEFAULT_START_DATE = \"2014-05-05\"
DEFAULT_END_DATE = datetime.now().strftime(\"%Y-%m-%d\")

# --- Setup Logging ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s', handlers=[logging.FileHandler(LOG_FILE), logging.StreamHandler()])

def get_session():
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
        'Referer': BASE_URL,
        'Origin': 'https://www.sharesansar.com',
        'X-Requested-With': 'XMLHttpRequest'
    })
    return session

def get_csrf_token(session):
    try:
        res = session.get(BASE_URL, timeout=30)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, 'lxml')
        token = soup.find('meta', {'name': '_token'})
        if token:
            return token.get('content')
        logging.error(\"CSRF meta tag not found.\")
    except Exception as e:
        logging.error(f\"Failed to get CSRF token: {e}\")
    return None

def scrape_index_history(start_date, end_date):
    session = get_session()
    token = get_csrf_token(session)
    if not token:
        logging.critical(\"Aborting: Could not get CSRF token.\")
        return

    logging.info(f\"Starting scrape for NEPSE Index from {start_date} to {end_date}\")

    all_data = []
    start_record = 0
    records_per_request = 50
    total_records = -1

    headers = [\"S.N.\", \"Date\", \"Open\", \"High\", \"Low\", \"Close\", \"Change\", \"% Change\", \"Turnover\"]

    while True:
        payload = {
            'draw': '1',
            'start': str(start_record),
            'length': str(records_per_request),
            'search[value]': '',
            'search[regex]': 'false',
            'index': '12',
            'from': start_date,
            'to': end_date,
            '_token': token
        }
        for i in range(9):
             payload[f'columns[{i}][data]'] = str(i)
             payload[f'columns[{i}][name]'] = ''
             payload[f'columns[{i}][searchable]'] = 'true'
             payload[f'columns[{i}][orderable]'] = 'true'
             payload[f'columns[{i}][search][value]'] = ''
             payload[f'columns[{i}][search][regex]'] = 'false'
        payload['order[0][column]'] = '8'
        payload['order[0][dir]'] = 'desc'

        try:
            res = session.post(AJAX_URL, data=payload, timeout=60)
            res.raise_for_status()
            json_data = res.json()

            if total_records == -1:
                total_records = json_data.get('recordsFiltered', 0)
                logging.info(f\"Found {total_records} total records to fetch.\")
                if total_records == 0:
                    break

            data_chunk = json_data.get('data', [])
            if not data_chunk:
                logging.info(\"No more data returned. Finishing scrape.\")
                break

            all_data.extend(data_chunk)
            logging.info(f\"Fetched {len(all_data)} / {total_records} records...\")

            start_record += len(data_chunk)
            if start_record >= total_records:
                break

        except Exception as e:
            logging.error(f\"An error occurred: {e}\")
            break

    if all_data:
        final_data = []
        for row in all_data:
            final_data.append([
                row.get('DT_Row_Index'),
                row.get('published_date'),
                row.get('open'),
                row.get('high'),
                row.get('low'),
                row.get('current'),
                row.get('change_'),
                row.get('per_change'),
                row.get('turnover')
            ])

        with open(RESULT_FILE, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(final_data)
        logging.info(f\"Successfully saved {len(final_data)} records to {RESULT_FILE}\")
    else:
        logging.warning(\"No data was scraped.\")

if __name__ == \"__main__\":
    parser = argparse.ArgumentParser(description=\"ShareSansar Index History Scraper\")
    parser.add_argument(\"--start\", type=str, default=DEFAULT_START_DATE, help=\"Start date (YYYY-MM-DD)\")
    parser.add_argument(\"--end\", type=str, default=DEFAULT_END_DATE, help=\"End date (YYYY-MM-DD)\")
    args = parser.parse_args()

    scrape_index_history(args.start, args.end)
