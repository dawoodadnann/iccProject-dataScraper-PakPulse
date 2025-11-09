import requests
from bs4 import BeautifulSoup
import pandas as pd
import datetime
import logging
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

START_URL = "https://ticketwala.pk/"
BASE_URL = "https://ticketwala.pk"

def init_driver():
    """Initializes and returns a headless Chrome driver."""
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    # Automatically manage the ChromeDriver binary
    return webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)

def scrape_ticketwala_events(max_events=50):
    """Scrapes events and workshops from ticketwala.pk."""
    driver = init_driver()
    data = []
    
    try:
        logging.info(f"Fetching data from: {START_URL}")
        driver.get(START_URL)
        # Give time for the JavaScript (React/Ant Design) to render all event cards
        time.sleep(5) 
        soup = BeautifulSoup(driver.page_source, "html.parser")

        # --- Target the main event sections ---
        # Select all relevant sections (Events, Workshops, etc.)
        event_sections = soup.select('section.custom-card.mb-8.mt-5')
        
        if not event_sections:
            logging.error("No main event sections found on the page.")
            return

        logging.info(f"Found {len(event_sections)} event sections.")
        
        event_count = 0
        
        for section in event_sections:
            # Determine the Category (e.g., "Events", "Workshops & Classes")
            category_tag = section.find('h2', class_='title-color')
            category = category_tag.get_text(strip=True) if category_tag else "General"
            
            # Target the event links within this section
            event_links = section.select('a[data-sentry-component="EventCard"]')
            
            logging.info(f"Processing category: **{category}** with {len(event_links)} items.")

            for link_tag in event_links:
                if event_count >= max_events:
                    logging.warning(f"Reached maximum limit of {max_events} events.")
                    break
                
                # The event details are primarily under the link tag
                href = link_tag.get('href')
                full_url = BASE_URL + href if href and href.startswith('/') else href

                # --- Extract Details from the Card ---
                card_container = link_tag.find('div', class_='event-card')
                
                # Title is in an <h4> inside the container
                title_tag = card_container.find('h4') if card_container else None
                title = title_tag.get_text(strip=True) if title_tag else "N/A"

                # Date and City are in <span> tags inside the bottom <div>
                details_div = card_container.find('div', class_='flex') if card_container else None
                
                if details_div:
                    spans = details_div.find_all('span', recursive=False)
                    event_date = spans[0].get_text(strip=True) if len(spans) > 0 else "N/A"
                    city = spans[-1].get_text(strip=True) if len(spans) > 1 else "N/A"
                else:
                    event_date = "N/A"
                    city = "N/A"

                data.append({
                    "source": "ticketwala.pk",
                    "category": category, 
                    "event_name": title,
                    "city": city,
                    "date_range": event_date,
                    "url": full_url,
                    "scraped_at": datetime.datetime.utcnow().isoformat() + "Z",
                })
                logging.info(f"Extracted: {title} | City: {city}")
                event_count += 1
            
            if event_count >= max_events:
                break


    except Exception as e:
        logging.error(f"An unexpected error occurred during scraping: {e}")
    finally:
        driver.quit()

    # --- CSV Format ---
    df = pd.DataFrame(
        data,
        columns=["source", "category", "event_name", "city", "date_range", "url", "scraped_at"],
    )

    csv_file = "pakistan_events.csv"
    df.to_csv(csv_file, index=False, encoding="utf-8-sig")
    logging.info(f"✅ Saved {len(df)} events to {csv_file}")

if __name__ == "__main__":
    # Scrape up to 50 events across all categories
    scrape_ticketwala_events(max_events=50)