import requests
from bs4 import BeautifulSoup
from ingest import ingest_text

def scrape_and_ingest(url: str):
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
    except Exception as e:
        return False, f"Failed to fetch URL: {e}"
    
    soup = BeautifulSoup(response.text, "html.parser")

    # Webpage ka main text extract karo (p, div etc.)
    paragraphs = [p.get_text() for p in soup.find_all("p")]
    text = "\n".join(paragraphs)

    if not text.strip():
        return False, "No text found on the webpage"
    
    # Ingest into ChromaDB
    chunks_added = ingest_text(text, source=url)
    return True, f"{chunks_added} chunks added from {url}"