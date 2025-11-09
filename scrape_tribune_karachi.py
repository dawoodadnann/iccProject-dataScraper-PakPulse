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

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

START_URL = "https://tribune.com.pk/pakistan/sindh/karachi"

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

def get_article_links(driver, url, max_links=50):
    driver.get(url)
    time.sleep(6)
    soup = BeautifulSoup(driver.page_source, "html.parser")

    links = []
    # **CHANGE THIS LINE:** Use '/story/' (singular) instead of '/stories/' (plural)
    for a in soup.select("a[href*='/story/']"):
        href = a["href"]
        if href.startswith("/"):
            href = "https://tribune.com.pk" + href
        # Additionally, filter out links that lead to the 'author' or 'webdesk' page
        if "tribune.com.pk/story/" in href and not any(ext in href for ext in ['/author/', '/webdesk/']):
            links.append(href)

    links = list(dict.fromkeys(links))
    logging.info(f"Found {len(links)} article links.")
    return links[:max_links]

def parse_article(driver, url):
    try:
        driver.get(url)
        time.sleep(3)
        soup = BeautifulSoup(driver.page_source, "html.parser")

        # Title
        title_tag = soup.find("h1") or soup.find("meta", property="og:title")
        title = (
            title_tag.get_text(strip=True)
            if title_tag and title_tag.name == 'h1'
            else title_tag.get("content", "").strip()
            if title_tag
            else None
        )

        # Date
        date_tag = soup.find("meta", property="article:published_time")
        news_date = date_tag.get("content", "").strip() if date_tag else None

        # Author
        author_tag = soup.find("span", class_="story-author") or soup.find("meta", attrs={"name": "author"})
        author = None
        if author_tag:
            if author_tag.name == 'span':
                author = author_tag.get_text(" ", strip=True).replace("By", "").strip()
            else:
                author = author_tag.get("content", "").strip()


        # Body - **FINAL IMPROVED LOGIC: Targeting the 'story-text' span**
        body = ""
        # 1. Target the primary article wrapper: <span class="story-text">
        # 2. Fallback to common div wrappers if the span is missed
        content = (
            soup.find("span", class_="story-text") or # <-- NEW CRUCIAL SELECTOR
            soup.find("div", class_="story-content") or 
            soup.find("div", class_="story-box") or
            soup.find("div", class_="col-md-9")
        )

        if content:
            # Find all paragraphs (<p>) within the identified content block
            # Filter for paragraphs longer than 30 characters
            ps = [p.get_text(" ", strip=True) for p in content.find_all("p") if len(p.get_text(strip=True)) > 30]
            body = "\n\n".join(ps)
        
        # Tags
        tags = [a.get_text(strip=True) for a in soup.select(".story-tags a")]
        tags = ", ".join(tags) if tags else None

        return {
            "source": "tribune.com.pk",
            "source_page": START_URL,
            "category": "Karachi News",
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

def scrape_tribune_karachi(max_articles=50):
    driver = init_driver()
    links = get_article_links(driver, START_URL, max_links=max_articles)
    data = []

    for idx, link in enumerate(links, 1):
        logging.info(f"Scraping article {idx}/{len(links)}: {link}")
        article = parse_article(driver, link)
        if article:
            data.append(article)
        time.sleep(1.5)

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

    csv_file = "tribune_karachi_news.csv"
    df.to_csv(csv_file, index=False, encoding="utf-8-sig")
    logging.info(f"✅ Saved {len(df)} articles to {csv_file}")

if __name__ == "__main__":
    scrape_tribune_karachi(max_articles=50)
