import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import logging
from datetime import datetime
from typing import List, Optional, Union
import os

# Set up logging for better tracking and debugging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Default date for TARIC queries (based on original user requirement)
DEFAULT_START_DATE = "2026-06-16"

class TaricScraper:
    """
    A class to handle scraping TARIC codes from the European Commission website.
    """
    BASE_URL = "https://ec.europa.eu/taxation_customs/dds2/taric/quota_tariff_details.jsp"

    def __init__(self, user_agent: Optional[str] = None):
        # Using a session for connection pooling and better performance
        self.session = requests.Session()
        self.headers = {
            'User-Agent': user_agent or 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        self.session.headers.update(self.headers)

    def fetch_taric_codes(self, order_number: str, start_date: str = DEFAULT_START_DATE) -> List[str]:
        """
        Fetches TARIC codes for a specific quota order number.

        Args:
            order_number: 6-digit quota order number.
            start_date: Start date for the query (YYYY-MM-DD). Defaults to DEFAULT_START_DATE.

        Returns:
            List of unique 10-digit TARIC codes.
        """
        params = {
            'Lang': 'en',
            'StartDate': start_date,
            'Code': order_number
        }

        try:
            # Added a timeout to prevent hanging
            response = self.session.get(self.BASE_URL, params=params, timeout=15)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')

            codes = set()
            # Searching for cells that look like TARIC codes (10 digits)
            for cell in soup.find_all('td'):
                text = cell.get_text(strip=True).replace(" ", "")
                # TARIC codes are typically 10 digits
                if len(text) == 10 and text.isdigit():
                    codes.add(text)

            return sorted(list(codes))
        except requests.RequestException as e:
            logger.error(f"Network error fetching order {order_number}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error fetching order {order_number}: {e}")

        return []

def process_excel(input_file: str, output_file: str, start_date: str = DEFAULT_START_DATE):
    """
    Processes an Excel file containing quota order numbers and fetches corresponding TARIC codes.

    Args:
        input_file: Path to the input Excel file.
        output_file: Path where the processed Excel file will be saved.
        start_date: The StartDate parameter for the TARIC query.
    """
    if not os.path.exists(input_file):
        logger.error(f"Input file not found: {input_file}")
        return

    try:
        # Load the reference file
        df = pd.read_excel(input_file)
    except Exception as e:
        logger.error(f"Failed to read Excel file: {e}")
        return

    # Column name validation
    if 'order_number' not in df.columns:
        logger.error("Column 'order_number' not found in the Excel file.")
        return

    scraper = TaricScraper()
    new_rows = []

    total_orders = len(df)
    logger.info(f"Starting scrape for {total_orders} orders...")

    for index, row in df.iterrows():
        # Handle potential data type issues (e.g., float if read from Excel)
        val = row['order_number']
        if pd.isna(val):
            logger.warning(f"Empty order number at row {index}, skipping.")
            continue

        # Extract digits and ensure 6 digits
        order_no = str(val).split('.')[0].strip().zfill(6)
        logger.info(f"[{index + 1}/{total_orders}] Processing Order: {order_no}")

        taric_codes = scraper.fetch_taric_codes(order_no, start_date=start_date)

        if taric_codes:
            for code in taric_codes:
                new_row = row.copy()
                new_row['taric_code'] = code
                new_rows.append(new_row)
        else:
            # If no codes found, keep original row with status
            new_row = row.copy()
            new_row['taric_code'] = "Not Found"
            new_rows.append(new_row)

        # Polite delay to avoid hitting the server too hard and getting blocked
        time.sleep(1)

    # Create new DataFrame and save
    if new_rows:
        result_df = pd.DataFrame(new_rows)
        try:
            result_df.to_excel(output_file, index=False)
            logger.info(f"Done! Results saved to {output_file}")
        except Exception as e:
            logger.error(f"Failed to save output Excel file: {e}")
    else:
        logger.warning("No data to save.")

if __name__ == "__main__":
    # Example usage:
    # process_excel('your_uploaded_file.xlsx', 'processed_taric_orders.xlsx')
    pass
