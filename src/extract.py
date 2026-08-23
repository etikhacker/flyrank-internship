"""
Stage 2: find all catalogue pages and every book link on them.
Stage 3: extract the eight raw fields from each book detail page.
"""
from datetime import datetime, timezone
from typing import List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup


def find_book_links(catalogue_html: str, page_url: str) -> List[str]:
    """Every book link on one catalogue page, as absolute URLs."""
    soup = BeautifulSoup(catalogue_html, "html.parser")
    links = []
    for article in soup.select("article.product_pod"):
        a = article.select_one("h3 a")
        if a and a.get("href"):
            links.append(urljoin(page_url, a["href"]))
    return links


def find_next_page(catalogue_html: str, page_url: str) -> Optional[str]:
    """The catalogue's own 'next' link, or None on the last page."""
    soup = BeautifulSoup(catalogue_html, "html.parser")
    next_li = soup.select_one("li.next a")
    if next_li and next_li.get("href"):
        return urljoin(page_url, next_li["href"])
    return None


def extract_book_record(detail_html: str, product_url: str, source_page: str) -> dict:
    """
    Pull the eight raw fields out of one book detail page.
    No cleaning here -- normalize.py turns this into checked data.
    """
    soup = BeautifulSoup(detail_html, "html.parser")
    main = soup.select_one("div.product_main") or soup

    title_tag = main.select_one("h1")
    title = title_tag.get_text(strip=True) if title_tag else ""

    price_tag = main.select_one("p.price_color")
    price_text = price_tag.get_text(strip=True) if price_tag else ""

    availability_tag = main.select_one("p.availability")
    availability_text = (
        " ".join(availability_tag.get_text(strip=True).split()) if availability_tag else ""
    )

    rating_tag = main.select_one("p.star-rating")
    rating_text = ""
    if rating_tag:
        classes = rating_tag.get("class", [])
        rating_text = next((c for c in classes if c != "star-rating"), "")

    description = None
    desc_heading = soup.select_one("#product_description")
    if desc_heading:
        desc_p = desc_heading.find_next_sibling("p")
        if desc_p:
            description = desc_p.get_text(strip=True) or None

    return {
        "title": title,
        "product_url": product_url,
        "price_text": price_text,
        "availability_text": availability_text,
        "rating_text": rating_text,
        "description": description,
        "source_page": source_page,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
