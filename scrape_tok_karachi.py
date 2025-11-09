# scrape_tok_karachi.py — updated version with title fix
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

START_URL = "https://timesofkarachi.pk/category/karachi-news/"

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
    """Fetch news article links and titles"""
    driver.get(url)
    time.sleep(5)
    soup = BeautifulSoup(driver.page_source, "html.parser")

    links = []
    articles = soup.find_all("article", class_="post")
    for article in articles:
        a_tag = article.find("a", href=True)
        if a_tag:
            href = a_tag["href"]
            title = a_tag.get_text(strip=True)
            if href.startswith("/"):
                href = "https://timesofkarachi.pk" + href
            if "timesofkarachi.pk" in href:
                links.append((href, title))
    links = list(dict.fromkeys(links))
    logging.info(f"Found {len(links)} article links.")
    return links[:max_links]

def parse_article(driver, url, fallback_title=None):
    """Scrape article details"""
    try:
        driver.get(url)
        time.sleep(3)
        soup = BeautifulSoup(driver.page_source, "html.parser")

        # Prefer article <h1>, else fallback title
        title_tag = soup.find("h1", class_="entry-title")
        title = title_tag.get_text(strip=True) if title_tag else fallback_title

        author_tag = soup.find("a", class_="url fn n")
        author = author_tag.get_text(strip=True) if author_tag else None

        date_tag = soup.find("time", class_="entry-date")
        news_date = date_tag.get("datetime") if date_tag and date_tag.has_attr("datetime") else (
            date_tag.get_text(strip=True) if date_tag else None
        )

        body = ""
        content_div = soup.find("div", class_="entry-content")
        if content_div:
            ps = [p.get_text(" ", strip=True) for p in content_div.find_all("p") if len(p.get_text(strip=True)) > 30]
            body = "\n\n".join(ps)

        tags = []
        footer = soup.find("footer", class_="entry-footer")
        if footer:
            tags = [a.get_text(strip=True) for a in footer.find_all("a", rel="tag")]
        tags = ", ".join(tags) if tags else None

        return {
            "source": "timesofkarachi.pk",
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

def scrape_tok_karachi(max_articles=50):
    driver = init_driver()
    links = get_article_links(driver, START_URL, max_links=max_articles)
    data = []

    for idx, (link, title) in enumerate(links, 1):
        logging.info(f"Scraping {idx}/{len(links)}: {link}")
        article = parse_article(driver, link, fallback_title=title)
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

    df.drop_duplicates(subset=["url"], inplace=True)
    csv_file = "tok_karachi_news.csv"
    df.to_csv(csv_file, index=False, encoding="utf-8-sig")
    logging.info(f"✅ Saved {len(df)} articles to {csv_file}")

if __name__ == "__main__":
    scrape_tok_karachi(max_articles=50)
