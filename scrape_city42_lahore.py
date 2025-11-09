import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import datetime
from urllib.parse import urljoin, urlparse
import logging
import re

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

BASE = "https://www.city42.tv"
START = "https://www.city42.tv/"  # main page has Lahore news
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "ur,en-US;q=0.9,en;q=0.8",  # prefer Urdu content
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1"
}
SLEEP = 2.0  # seconds between requests

def get_listing_page(url):
    """Fetch and parse a listing page."""
    session = requests.Session()
    r = session.get(url, headers=HEADERS, timeout=15)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")

def extract_article_urls_from_listing(soup):
    """Extract article URLs from the City42 listing page."""
    links = set()
    # City42 typically uses various article containers
    articles = soup.find_all(["article", "div"], class_=re.compile(r"post|news-item"))
    
    for article in articles:
        link = article.find("a", href=True)
        if link and link["href"]:
            url = link["href"]
            if not url.startswith(("http://", "https://")):
                url = urljoin(BASE, url)
            if BASE in url:  # only keep internal links
                links.add(url)
    
    return sorted(links)

def parse_article(url):
    """Parse a City42 article page."""
    logging.info("Parsing %s", url)
    session = requests.Session()
    r = session.get(url, headers=HEADERS, timeout=15)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    # title: try article header first, then OG tags
    title = None
    header = soup.find("h1", class_=re.compile(r"entry-title|post-title"))
    if header:
        title = header.get_text(strip=True)
    if not title:
        title_meta = soup.find("meta", property="og:title")
        if title_meta and title_meta.get("content"):
            title = title_meta["content"].strip()

    # date: try published time meta or article date
    news_date = None
    date_meta = soup.find("meta", property="article:published_time")
    if date_meta and date_meta.get("content"):
        news_date = date_meta["content"].strip()
    if not news_date:
        date_elem = soup.find(["time", "span"], class_=re.compile(r"date|time|posted-on"))
        if date_elem:
            news_date = date_elem.get("datetime", date_elem.get_text(strip=True))

    # author
    author = None
    author_meta = soup.find("meta", property="article:author")
    if author_meta and author_meta.get("content"):
        author = author_meta["content"].strip()
    if not author:
        author_elem = soup.find(["span", "a"], class_=re.compile(r"author|byline"))
        if author_elem:
            author = author_elem.get_text(strip=True)

    # category
    category = "Lahore News"  # since this is specifically for Lahore news

    # body: look for main article content
    body = ""
    article_content = soup.find(["div", "article"], class_=re.compile(r"entry-content|article-content|post-content"))
    if article_content:
        # gather all paragraphs
        paragraphs = []
        for p in article_content.find_all("p"):
            text = p.get_text(separator=" ", strip=True)
            if not text or len(text) < 30:  # skip short captions
                continue
            paragraphs.append(text)
        body = "\n\n".join(paragraphs).strip()

    # tags
    tags = []
    tags_container = soup.find(["div", "footer"], class_=re.compile(r"tags|post-tags"))
    if tags_container:
        for tag in tags_container.find_all("a"):
            tags.append(tag.get_text(strip=True))
    tags = ", ".join(tags) if tags else None

    return {
        "source": "city42.tv",
        "source_page": url,
        "category": category,
        "title": title,
        "body": body,
        "author": author,
        "news_date": news_date,
        "url": url,
        "scraped_at": datetime.datetime.utcnow().isoformat() + "Z",
        "tags": tags
    }

def crawl_start_page(start_url, max_articles=50):
    """Crawl the City42 news listing page and collect articles."""
    soup = get_listing_page(start_url)
    urls = extract_article_urls_from_listing(soup)
    logging.info("Found %d candidate URLs on listing page", len(urls))
    
    results = []
    count = 0
    for u in urls:
        if count >= max_articles:
            break
        try:
            data = parse_article(u)
            if data["title"] and data["body"]:  # only add if we got minimum content
                results.append(data)
                count += 1
        except Exception as e:
            logging.exception("Failed parsing %s: %s", u, e)
        time.sleep(SLEEP)
    return results

if __name__ == "__main__":
    results = crawl_start_page(START, max_articles=40)

    df = pd.DataFrame(results, columns=[
        "source", "source_page", "category", "title", "body", "author", 
        "news_date", "url", "scraped_at", "tags"
    ])

    # dedupe by URL
    df.drop_duplicates(subset=["url"], inplace=True)

    # Save CSV and Excel with source prefix
    # Use utf-8-sig encoding to properly handle Urdu text
    csv_file = "city42_lahore_news.csv"
    xlsx_file = "city42_lahore_news.xlsx"
    df.to_csv(csv_file, index=False, encoding="utf-8-sig")
    df.to_excel(xlsx_file, index=False)
    print(f"Saved {len(df)} rows to {csv_file} and {xlsx_file}")