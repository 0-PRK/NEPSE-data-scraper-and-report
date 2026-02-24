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
import argparse
from bs4 import BeautifulSoup
from datetime import datetime
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --- Configuration ---
LOG_FILE = os.path.join(LOGS_DIR, "debug_scraper.log")
RESULT_FILE = os.path.join(DATA_DIR, "nepse_index_history.csv"
BASE_URL = "https://www.sharesansar.com/index-history-data"
AJAX_URL = "https://www.sharesansar.com/index-history-data"

def get_session():
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
    })
    return session

def debug_fetch_page():
    """Fetches the page and saves its content for debugging."""
    logging.info(f"DEBUG: Fetching page content from {BASE_URL}")
    session = get_session()
    try:
        res = session.get(BASE_URL, timeout=30)
        res.raise_for_status()
        with open("debug.html", "w", encoding="utf-8") as f:
            f.write(res.text)
        logging.info("DEBUG: Page content saved to debug.html")
        
        # Also try to find the token here
        soup = BeautifulSoup(res.content, 'html.parser')
        token = soup.find('input', {'name': '_token'})
        if token:
            logging.info(f"DEBUG: Found token in debug fetch: {token.get('value')}")
        else:
            logging.error("DEBUG: Still could not find CSRF token in debug fetch.")

    except Exception as e:
        logging.error(f"DEBUG: An error occurred during fetch: {e}")

if __name__ == "__main__":
    debug_fetch_page()


