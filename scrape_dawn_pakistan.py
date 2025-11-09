# scrape_dawn_pakistan.py
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import pandas as pd
import time
import datetime
import logging
import re

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

START_URL = "https://www.dawn.com/pakistan"

def init_driver():
    """Initialize headless Chrome browser"""
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    return driver


def get_article_links(driver, url, max_links=50):
    """Fetch latest article links from Dawn Pakistan page"""
    driver.get(url)
    time.sleep(6)  # allow JS to load fully
    articles = driver.find_elements(By.CSS_SELECTOR, "a[href*='/news/']")
    links = [a.get_attribute("href") for a in articles if a.get_attribute("href") and "/news/" in a.get_attribute("href")]
    links = [l for l in links if re.search(r"https://www\.dawn\.com/news/\d+", l)]
    links = list(dict.fromkeys(links))  # remove duplicates while preserving order
    logging.info(f"Found {len(links)} article links.")
    return links[:max_links]


def parse_article(driver, url):
    """Open article and extract structured data"""
    try:
        driver.get(url)
        time.sleep(3)
        html = driver.page_source
        soup = BeautifulSoup(html, "html.parser")

        # Title
        title_tag = soup.find("meta", property="og:title") or soup.find("h1")
        title = (
            title_tag.get("content").strip()
            if title_tag and title_tag.has_attr("content")
            else title_tag.get_text(strip=True)
            if title_tag
            else None
        )

        # Date
        date_tag = soup.find("meta", property="article:published_time")
        news_date = date_tag.get("content").strip() if date_tag and date_tag.has_attr("content") else None

        # Author
        author_tag = soup.find("meta", attrs={"name": "author"})
        author = author_tag.get("content").strip() if author_tag and author_tag.has_attr("content") else None

        # Category
        category_tag = soup.find("meta", property="article:section")
        category = (
            category_tag.get("content").strip()
            if category_tag and category_tag.has_attr("content")
            else "Pakistan"
        )

        # Tags (keywords)
        tags_meta = soup.find("meta", attrs={"name": "news_keywords"}) or soup.find(
            "meta", attrs={"name": "keywords"}
        )
        tags = tags_meta.get("content").strip() if tags_meta and tags_meta.has_attr("content") else None

        # Body text
        paragraphs = [
            p.get_text(strip=True) for p in soup.find_all("p") if len(p.get_text(strip=True)) > 40
        ]
        body = "\n\n".join(paragraphs).strip()

        return {
            "source": "Dawn",
            "source_page": START_URL,
            "category": category,
            "title": title,
            "body": body,
            "author": author,
            "news_date": news_date,
            "url": url,
            "scraped_at": datetime.datetime.utcnow().isoformat() + "Z",
            "tags": tags,
        }

    except Exception as e:
        logging.error(f"Error parsing {url}: {e}")
        return None


def scrape_dawn_pakistan(max_articles=50):
    """Main scraper function"""
    driver = init_driver()
    links = get_article_links(driver, START_URL, max_links=max_articles)
    data = []

    for idx, link in enumerate(links, 1):
        logging.info(f"Scraping article {idx}/{len(links)}: {link}")
        article = parse_article(driver, link)
        if article:
            data.append(article)
        time.sleep(1.5)  # polite delay between articles

    driver.quit()

    df = pd.DataFrame(
        data,
        columns=[
            "source",
            "source_page",
            "category",
            "title",
            "body",
            "author",
            "news_date",
            "url",
            "scraped_at",
            "tags",
        ],
    )

    csv_file = "dawn_pakistan_news.csv"
    df.to_csv(csv_file, index=False, encoding="utf-8-sig")
    logging.info(f"✅ Saved {len(df)} articles to {csv_file}")
    return df


if __name__ == "__main__":
    scrape_dawn_pakistan(max_articles=50)
