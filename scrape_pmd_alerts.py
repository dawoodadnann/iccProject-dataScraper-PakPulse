import requests
from bs4 import BeautifulSoup
import pandas as pd
import datetime
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

BASE_URL = "https://nwfc.pmd.gov.pk/new/"
WEEKLY_URL = BASE_URL + "weekly-outlook-en.php"
DAILY_URL = BASE_URL + "daily-forecast-en.php"

# --- Helper Functions ---

def fetch_page_soup(url):
    """Fetches HTML content and returns a BeautifulSoup object."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        return BeautifulSoup(response.content, "html.parser")
    except requests.exceptions.RequestException as e:
        logging.error(f"Error fetching {url}: {e}")
        return None

def scrape_weekly_outlook(soup):
    """Scrapes the weekly forecast table."""
    weekly_data = []
    
    # --- 1. Extract Synoptic Situation ---
    synoptic_situation_text = 'N/A'
    
    # The Synoptic Situation text is inside an <h5> tag, a sibling of the Issue Date <div>.
    # We can find the main container that holds both the date line and the synoptic text.
    main_outlook_container = soup.find('div', id='printableArea')
    
    if main_outlook_container:
        # The synoptic text is inside an <h5> which is a direct child of the <div> that follows the header row
        synoptic_text_tag = main_outlook_container.find('h5', style=lambda s: s and 'text-align:justify' in s)
        if synoptic_text_tag:
            synoptic_situation_text = synoptic_text_tag.get_text(strip=True)
            
        # The Issue Date is inside an <h5> tag
        issue_date_tag = main_outlook_container.find('h5', style=lambda s: s and 'float:right' in s)
        issue_date = issue_date_tag.get_text(strip=True).replace('Issue Date:', '').strip() if issue_date_tag else 'N/A'
    else:
        logging.warning("Could not find the main weekly outlook container (#printableArea).")
        return []

    # --- 2. Scrape the table ---
    table = soup.find('table', class_='table-bordered')
    if table:
        for row in table.find('tbody').find_all('tr'):
            cols = row.find_all('td')
            if len(cols) == 2:
                # Clean up date/day from first column
                date_day_parts = cols[0].get_text(' ', strip=True).split(' ')
                date_day = " ".join(date_day_parts)
                
                weekly_data.append({
                    "data_type": "Weekly Outlook",
                    "region": "Pakistan",
                    "date": date_day,
                    "city": None, # Not applicable for weekly overview
                    "forecast_text": cols[1].get_text(strip=True),
                    "synoptic_situation": synoptic_situation_text,
                    "issue_date": issue_date,
                    "humidity": None, "min_temp": None, "day1_temp": None, "day2_temp": None, "day3_temp": None
                })
    return weekly_data

def scrape_daily_city_forecasts(soup):
    """Scrapes the detailed city forecasts from the daily page tabs."""
    city_data = []

    # Scrape Tabular Data (City-wise)
    tabs = soup.find('ul', class_='nav-tabs')
    tab_panes = soup.find('div', class_='tab-content')

    if tabs and tab_panes:
        # Get region names (e.g., Islamabad, Balochistan, Sindh)
        regions = [li.get_text(strip=True) for li in tabs.find_all('li')]
        
        for region in regions:
            tab_id = f'tab{regions.index(region) + 1}'
            tab_pane = tab_panes.find('div', id=tab_id)
            
            if tab_pane:
                # Find the main advisory text (e.g., Sunday/Monday outlook)
                advisory_tag = tab_pane.find('div', class_='well')
                advisory_text = advisory_tag.get_text(' ', strip=True) if advisory_tag else 'N/A'
                
                # Find the main table inside the tab
                table = tab_pane.find('table', class_='table-bordered')
                if table:
                    headers = [th.get_text(strip=True) for th in table.find('thead').find_all('th')]
                    
                    for row in table.find('tbody').find_all('tr'):
                        cols = row.find_all('td')
                        if len(cols) >= 6:
                            # Extracting City, Humidity, Min Temp, and the next 3 days' forecast/temp
                            city_data.append({
                                "data_type": "Daily City Forecast",
                                "region": region,
                                "date": "Multi-Day", # Not applicable for this multi-day forecast table
                                "city": cols[0].get_text(strip=True),
                                "forecast_text": advisory_text,
                                "humidity": cols[1].get_text(strip=True),
                                "min_temp": cols[2].get_text(strip=True),
                                "day1_temp": cols[3].find('h5').get_text(strip=True) if cols[3].find('h5') else 'N/A',
                                "day2_temp": cols[4].find('h5').get_text(strip=True) if cols[4].find('h5') else 'N/A',
                                "day3_temp": cols[5].find('h5').get_text(strip=True) if cols[5].find('h5') else 'N/A',
                                "synoptic_situation": None, "issue_date": None
                            })
    return city_data


def scrape_pmd_forecasts():
    """Main function to orchestrate PMD scraping."""
    
    all_data = []

    logging.info("--- Scraping Weekly Outlook ---")
    weekly_soup = fetch_page_soup(WEEKLY_URL)
    if weekly_soup:
        all_data.extend(scrape_weekly_outlook(weekly_soup))

    logging.info("--- Scraping Daily City Forecasts ---")
    daily_soup = fetch_page_soup(DAILY_URL)
    if daily_soup:
        all_data.extend(scrape_daily_city_forecasts(daily_soup))
    
    # --- Final CSV Format ---
    if all_data:
        df = pd.DataFrame(all_data)
        # Reorder and filter columns for the final CSV
        final_columns = [
            "data_type", "region", "date", "city", "forecast_text", 
            "humidity", "min_temp", "day1_temp", "day2_temp", "day3_temp", 
            "synoptic_situation", "issue_date"
        ]
        
        # Fill missing columns/Nones before final column selection
        for col in final_columns:
            if col not in df.columns:
                df[col] = None 
                
        df = df[final_columns]
        
        csv_file = "pmd_weather_forecasts.csv"
        df.to_csv(csv_file, index=False, encoding="utf-8-sig")
        logging.info(f"✅ Saved a total of {len(df)} forecast entries to {csv_file}")
    else:
        logging.warning("No data was successfully scraped from PMD pages.")


if __name__ == "__main__":
    scrape_pmd_forecasts()