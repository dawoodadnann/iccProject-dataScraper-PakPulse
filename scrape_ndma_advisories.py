import requests
from bs4 import BeautifulSoup
import pandas as pd
import datetime
import logging
from pypdf import PdfReader # Library for PDF extraction
from io import BytesIO      # To handle PDF data in memory

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

START_URL = "https://www.ndma.gov.pk/advisories"
BASE_URL = "https://www.ndma.gov.pk/"

def get_pdf_first_page_text(pdf_url):
    """Downloads a PDF from a URL and extracts text from the first page."""
    try:
        pdf_response = requests.get(pdf_url, timeout=20)
        pdf_response.raise_for_status()

        # Use BytesIO to handle the file in memory without saving to disk
        pdf_file = BytesIO(pdf_response.content)
        reader = PdfReader(pdf_file)
        
        if reader.pages:
            first_page = reader.pages[0]
            # Use 'layout' mode for better structure preservation
            text = first_page.extract_text(extraction_mode="layout")
            # Limit the text to the first 1000 characters for a summary
            return text[:1000].strip().replace('\n', ' ')
        
        return "Could not read any pages from PDF."
        
    except requests.exceptions.RequestException as e:
        logging.error(f"Error fetching PDF {pdf_url}: {e}")
        return f"Error fetching PDF: {e}"
    except Exception as e:
        # Catches pypdf-specific errors (e.g., encrypted or corrupt PDF)
        logging.warning(f"Error processing PDF {pdf_url}: {e}")
        return f"Error processing PDF: {e}"

def scrape_ndma_advisories(max_alerts=30):
    """Scrapes NDMA Advisories for Alerts, Dates, Links, and PDF text."""
    data = []
    
    try:
        # 1. Fetch the page content
        logging.info(f"Fetching data from: {START_URL}")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        response = requests.get(START_URL, headers=headers, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")

        # 2. Find all advisory links based on your snippet's structure
        # Target the <a> tags within the advisory list container
        advisory_links = soup.select('div.advisory-list a[href$=".pdf"]')
        
        if not advisory_links:
            logging.error("No advisory links found with the new selector. Check the website structure.")
            return

        for idx, link_tag in enumerate(advisory_links[:max_alerts]):
            
            # Extract URL
            href = link_tag.get('href')
            full_url = href if href.startswith('http') else BASE_URL.rstrip('/') + href

            # Traverse up to find the advisory-card parent and then down for content
            advisory_card = link_tag.find('div', class_='advisory-card')
            
            # Extract Title
            title_tag = advisory_card.find('h4', class_='advisory-title')
            title = title_tag.get_text(strip=True).replace('\n', ' ') if title_tag else "No Title Found"

            # Extract Date
            date_tag = advisory_card.find('p', class_='advisory-date')
            date_str = date_tag.get_text(strip=True) if date_tag else "N/A"
            
            # 3. Extract PDF Body/Details
            logging.info(f"-> Extracting PDF text for: {title[:50]}...")
            pdf_text_summary = get_pdf_first_page_text(full_url)
            
            data.append({
                "source": "ndma.gov.pk",
                "category": "Emergency Advisory",
                "title": title,
                "news_date": date_str,
                "url": full_url,
                "pdf_summary": pdf_text_summary, # New field for PDF content
                "scraped_at": datetime.datetime.utcnow().isoformat() + "Z",
            })
            logging.info(f"Extracted Advisory {idx+1}: {title}")

        # 4. Save to DataFrame
        df = pd.DataFrame(data, columns=["source", "category", "title", "news_date", "url", "pdf_summary", "scraped_at"])
        csv_file = "ndma_emergency_advisories.csv"
        df.to_csv(csv_file, index=False, encoding="utf-8-sig")
        logging.info(f"✅ Saved {len(df)} alerts to {csv_file}")
        
    except requests.exceptions.RequestException as e:
        logging.error(f"Error fetching NDMA page: {e}")
    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    scrape_ndma_advisories(max_alerts=10) # Reduced max_alerts to 10 for faster testing