# scrape_tok_weather.py — updated version with hourly + 3-day forecast
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import pandas as pd
import datetime
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

URL = "https://timesofkarachi.pk/karachi-weather/"

def init_driver():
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
    return webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)

def parse_weather_table(table_soup):
    """Convert a weather table to a list of dictionaries"""
    headers = [th.get_text(strip=True) for th in table_soup.find_all("th")]
    rows = []
    for tr in table_soup.find_all("tr")[1:]:
        cols = [td.get_text(strip=True) for td in tr.find_all("td")]
        if cols:
            row_data = dict(zip(headers, cols))
            rows.append(row_data)
    return rows

def scrape_weather():
    driver = init_driver()
    driver.get(URL)
    time.sleep(5)
    soup = BeautifulSoup(driver.page_source, "html.parser")
    driver.quit()

    all_rows = []
    sections = soup.find_all("h3", class_="tok_weather_heading")

    for heading in sections:
        section_title = heading.get_text(strip=True)
        table = heading.find_next("table")
        if table:
            table_data = parse_weather_table(table)
            for row in table_data:
                row.update({
                    "category": section_title,
                    "source": "timesofkarachi.pk",
                    "source_page": URL,
                    "title": "Karachi Weather Forecast",
                    "author": None,
                    "news_date": datetime.date.today().isoformat(),
                    "url": URL,
                    "scraped_at": datetime.datetime.utcnow().isoformat() + "Z",
                    "tags": "weather, forecast, karachi"
                })
                all_rows.append(row)

    df = pd.DataFrame(all_rows)
    csv_file = "tok_karachi_weather.csv"
    df.to_csv(csv_file, index=False, encoding="utf-8-sig")
    logging.info(f"✅ Saved {len(df)} forecast rows to {csv_file}")

if __name__ == "__main__":
    scrape_weather()
