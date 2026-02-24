import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime
import psycopg2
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
from dotenv import load_dotenv
import logging
import time

load_dotenv(override=True)

DB_HOST = "127.0.0.1"
DB_PORT = "5435"
DB_USER = "postgres"
DB_PASSWORD = "iwillnottellu1"
DB_NAME = "nepse_edge"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("daily_prices_scraper.log"),
        logging.StreamHandler()
    ]
)

def get_db_connection():
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            dbname=DB_NAME
        )
        return conn
    except Exception as e:
        logging.error(f"Connection failed: {e}")
        return None

def fetch_company_symbols():
    conn = get_db_connection()
    if not conn:
        return []
    
    symbols = []
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, symbol FROM companies ORDER BY symbol")
        symbols = cursor.fetchall()
        cursor.close()
    except Exception as e:
        logging.error(f"Error fetching company symbols: {e}")
    finally:
        conn.close()
    return symbols

def scrape_merolagani_daily_prices(company_symbol, company_id, start_date_str="2014-01-01"):
    logging.info(f"Scraping Merolagani for {company_symbol} (ID: {company_id}) from {start_date_str}")
    base_url = "https://merolagani.com/CompanyDetail.aspx"
    
    all_price_data = []
    
    # Merolagani requires POST request with __EVENTTARGET and other viewstate data for pagination/filtering
    # This is a simplified approach, actual scraping might need to handle viewstate and postbacks.
    # For initial implementation, we'll try to fetch the 'Historical Data' tab directly or assume default view.

    try:
        # Step 1: Get initial page to extract viewstate values (complex for a simple script)
        # For a robust solution, one would need to parse __VIEWSTATE, __EVENTVALIDATION etc.
        # Given the scope, I will attempt to get the data by directly accessing a known "historical data" URL pattern if available, or simulate basic form submission.
        
        # Merolagani's historical data is often loaded via AJAX or dynamically.
        # A more direct approach might be to look for a specific API endpoint or table.
        # For simplicity, let's assume we can fetch data directly for historical table view.

        # Attempt to access the historical data section or a downloadable CSV if available.
        # This part is highly dependent on merolagani's current website structure.
        # A common pattern is that historical data is loaded into a table via JavaScript.
        # Direct requests to get this data might involve analyzing network requests in a browser.

        # Placeholder: Assume Merolagani allows direct table scraping by navigating to historical data page.
        # This might not work and requires detailed investigation of merolagani website.
        
        headers = {'User-Agent': 'Mozilla/5.0'} # Mimic a browser
        response = requests.get(f"{base_url}?symbol={company_symbol}", headers=headers, timeout=30)
        response.raise_for_status() # Raise an exception for HTTP errors
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Find the historical data table - this locator will likely need adjustment
        historical_table = soup.find('table', {'class': 'table table-hover live-trading-table'}) 

        if not historical_table:
            logging.warning(f"Historical data table not found for {company_symbol} on Merolagani. Skipping.")
            return []

        rows = historical_table.find_all('tr')
        
        # Assuming header row is present
        # Headers: Date, Open, High, Low, Close, Volume, Turnover, Transactions
        
        for row in rows[1:]: # Skip header row
            cols = row.find_all('td')
            if len(cols) == 8: # Expecting 8 columns
                date_str = cols[0].text.strip()
                try:
                    trade_date = datetime.strptime(date_str, '%Y-%m-%d').date() # Adjust format if needed
                except ValueError:
                    logging.warning(f"Could not parse date {date_str} for {company_symbol}. Skipping row.")
                    continue
                
                # Convert financial strings to NUMERIC-compatible format (remove commas)
                open_price = float(cols[1].text.strip().replace(',', ''))
                high_price = float(cols[2].text.strip().replace(',', ''))
                low_price = float(cols[3].text.strip().replace(',', ''))
                close_price = float(cols[4].text.strip().replace(',', ''))
                volume = int(cols[5].text.strip().replace(',', ''))
                amount = float(cols[6].text.strip().replace(',', ''))
                transactions = int(cols[7].text.strip().replace(',', ''))

                all_price_data.append((
                    company_id, trade_date, open_price, high_price, low_price,
                    close_price, volume, amount, transactions
                ))
            else:
                logging.warning(f"Row for {company_symbol} had unexpected number of columns: {len(cols)}. Skipping.")
        
    except requests.exceptions.RequestException as e:
        logging.error(f"Network error scraping {company_symbol} from Merolagani: {e}")
    except Exception as e:
        logging.error(f"Error parsing Merolagani data for {company_symbol}: {e}")
        
    return all_price_data

def insert_daily_prices(conn, prices_data):
    if not prices_data:
        return 0
    
    cursor = conn.cursor()
    inserted_count = 0
    
    # Use copy_from for bulk insertion
    # Format: company_id, trade_date, open_price, high_price, low_price, close_price, volume, trade_amount, transactions
    
    try:
        # Create a file-like object from the list of tuples
        buffer = io.StringIO()
        for row in prices_data:
            buffer.write('\t'.join(map(str, row)) + '\n')
        buffer.seek(0)
        
        cursor.copy_from(
            buffer,
            'daily_prices',
            sep='	',
            columns=('company_id', 'trade_date', 'open_price', 'high_price', 'low_price', 'close_price', 'volume', 'trade_amount', 'transactions')
        )
        conn.commit()
        inserted_count = len(prices_data)
        logging.info(f"Successfully inserted {inserted_count} daily prices.")
    except Exception as e:
        conn.rollback()
        logging.error(f"Error inserting daily prices: {e}")
    finally:
        cursor.close()
    return inserted_count


if __name__ == "__main__":
    companies = fetch_company_symbols()
    
    if not companies:
        logging.error("No companies found to scrape.")
        exit()

    logging.info(f"Found {len(companies)} companies to process.")
    
    total_scraped = 0
    
    # To handle potential anti-scraping measures, add delays
    delay_seconds = 2 # seconds between company scrapes
    
    for company_id, symbol in companies:
        prices_data = scrape_merolagani_daily_prices(symbol, company_id)
        if prices_data:
            conn = get_db_connection() # Get a new connection for each insert
            if conn:
                inserted = insert_daily_prices(conn, prices_data)
                total_scraped += inserted
                conn.close()
        time.sleep(delay_seconds) # Be polite to the server

    logging.info(f"Daily price scraping complete. Total records inserted: {total_scraped}")


