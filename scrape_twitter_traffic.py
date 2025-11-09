from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import pandas as pd
import time
import datetime
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

# --- Configuration ---
SEARCH_URL = "https://x.com/Khitrafficpol" 

# Reuse the reliable driver initialization
def init_driver():
    """Initializes and returns a safe, isolated, headless Chrome driver."""
    chrome_options = Options()
    # Ensure headless mode is set
    chrome_options.add_argument("--headless=new") 
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--window-size=1920,1080")
    # This prevents your local account/cookies from being loaded
    chrome_options.add_argument("--incognito") 
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    # Use ChromeDriverManager to automatically handle the driver
    return webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)

def scrape_direct_x_tweets(max_tweets=10):
    driver = init_driver()
    data = []

    try:
        driver.get(SEARCH_URL)
        logging.info(f"Fetching tweets directly from: {SEARCH_URL}")
        
        # 1. Wait for initial content load
        time.sleep(7) 
        
        # 2. Scroll to load more tweets dynamically (X is infinite scroll)
        SCROLL_PAUSE_TIME = 2
        last_height = driver.execute_script("return document.body.scrollHeight")
        
        # Perform 3 scrolls to ensure enough content loads
        for i in range(3):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(SCROLL_PAUSE_TIME)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
            logging.info(f"Scrolled to load more tweets. Scroll count: {i+1}")
            
        soup = BeautifulSoup(driver.page_source, "html.parser")

        # 3. Target the tweet cards (Volatile Selector)
        tweet_cards = soup.select('div[data-testid="tweet"]')
        
        if not tweet_cards:
            logging.warning("No tweet cards found with data-testid selector. Scraping may have been blocked or selectors changed.")
            return

        for idx, card in enumerate(tweet_cards[:max_tweets], 1):
            # Text is usually inside a specific div within the card
            # This selector is usually stable for the tweet body text
            text_tag = card.select_one('div[data-testid="tweetText"]')
            
            # Find the link to the specific tweet (optional but better)
            # Link is often associated with the 'time' tag
            time_link_tag = card.select_one('a[role="link"] time')
            
            title = text_tag.get_text(strip=True) if text_tag else "Tweet text N/A"
            
            if time_link_tag and time_link_tag.parent.get('href'):
                href = "https://x.com" + time_link_tag.parent['href']
            else:
                # Fallback to the profile page
                href = SEARCH_URL
            
            data.append({
                "source": "x.com (@Khitrafficpol)",
                "category": "Traffic Update",
                "title": title,
                "url": href,
                "scraped_at": datetime.datetime.utcnow().isoformat() + "Z",
            })
            logging.info(f"Extracted Tweet {idx}: {title[:50]}...")
            
    except Exception as e:
        logging.error(f"Error scraping direct X page: {e}")
    finally:
        driver.quit()

    # --- CSV Format ---
    df = pd.DataFrame(data, columns=["source", "category", "title", "url", "scraped_at"])
    csv_file = "karachi_traffic_updates.csv"
    df.to_csv(csv_file, index=False, encoding="utf-8-sig")
    logging.info(f"✅ Saved {len(df)} traffic alerts to {csv_file}")

if __name__ == "__main__":
    scrape_direct_x_tweets(max_tweets=10)