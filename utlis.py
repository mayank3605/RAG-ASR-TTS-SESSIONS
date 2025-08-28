# import os
# import uuid
# import requests
# from bs4 import BeautifulSoup
# from fastapi import HTTPException
# from PyPDF2 import PdfReader


# def extract_text_from_pdf(pdf_path: str) -> str:
#     text = ""
#     try:
#         reader = PdfReader(pdf_path)
#         for page in reader.pages:
#             text += page.extract_text() or ""
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=f"Failed to read PDF: {str(e)}")
#     return text


# def scrape_website(url: str) -> str:
#     """Fetch website content and return plain text."""
#     try:
#         response = requests.get(url, timeout=10)
#         response.raise_for_status()
#         soup = BeautifulSoup(response.text, "html.parser")
#         text = soup.get_text(separator=" ", strip=True)
#         return text
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=f"Failed to fetch URL: {str(e)}")


# backend/utlis.py
from fastapi import HTTPException
from PyPDF2 import PdfReader
import requests
from bs4 import BeautifulSoup

def extract_text_from_pdf(pdf_path: str) -> str:
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        return text
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read PDF: {str(e)}")

def scrape_website(url: str) -> str:
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        paragraphs = [p.get_text(strip=True) for p in soup.find_all("p")]
        text = "\n".join(paragraphs).strip()
        if not text:
            text = soup.get_text(separator=" ", strip=True)
        return text
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch URL: {str(e)}")
