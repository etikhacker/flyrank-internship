"""
Parser tests -- run offline, no network needed.

    python -m pytest tests/ -v
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.extract import extract_book_record, find_book_links, find_next_page
from src.normalize import normalize_record, price_text_to_gbp
from src.validate import validate_record
from pydantic import ValidationError

FIXTURES = Path(__file__).parent / "fixtures"


def read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# 1. price normalization
def test_price_text_to_gbp():
    assert price_text_to_gbp("£51.77") == 51.77
    assert price_text_to_gbp("£1,234.50") == 1234.50


def test_price_text_to_gbp_bad_input_raises():
    with pytest.raises(ValueError):
        price_text_to_gbp("not a price")


# 2. relative -> absolute URLs
def test_find_book_links_are_absolute():
    html = read_fixture("catalogue_page.html")
    links = find_book_links(html, "https://books.toscrape.com/catalogue/page-1.html")
    assert all(link.startswith("https://books.toscrape.com/") for link in links)
    assert "a-light-in-the-attic_1000" in links[0]


# 3. missing description
def test_missing_description_is_none():
    html = read_fixture("book_missing_description.html")
    record = extract_book_record(html, "https://books.toscrape.com/catalogue/soumission_998/index.html",
                                   "https://books.toscrape.com/catalogue/page-1.html")
    assert record["description"] is None
    assert record["title"] == "Soumission"


def test_present_description_is_captured():
    html = read_fixture("book_with_description.html")
    record = extract_book_record(html, "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
                                   "https://books.toscrape.com/catalogue/page-1.html")
    assert record["description"] is not None
    assert "bestselling classic" in record["description"]
    assert record["rating_text"] == "Three"


# 4. duplicate URLs
def test_duplicate_links_are_deduped_by_caller():
    html = read_fixture("catalogue_page.html")
    links = find_book_links(html, "https://books.toscrape.com/catalogue/page-1.html")
    # the fixture deliberately repeats the first book -- raw extraction keeps it,
    # de-duping is main.py's job (via dict.fromkeys), which we check here too
    deduped = list(dict.fromkeys(links))
    assert len(links) == 3
    assert len(deduped) == 2


def test_next_page_link_found_and_absent():
    html_with_next = read_fixture("catalogue_page.html")
    next_url = find_next_page(html_with_next, "https://books.toscrape.com/catalogue/page-1.html")
    assert next_url == "https://books.toscrape.com/catalogue/page-2.html"

    html_last_page = read_fixture("catalogue_last_page.html")
    assert find_next_page(html_last_page, "https://books.toscrape.com/catalogue/page-3.html") is None


# 5. one malformed fixture -> validation catches it, never crashes the pipeline
def test_malformed_page_fails_validation_not_the_program():
    html = read_fixture("book_malformed.html")
    raw = extract_book_record(html, "https://books.toscrape.com/catalogue/broken_1/index.html",
                               "https://books.toscrape.com/catalogue/page-1.html")
    assert raw["price_text"] == ""  # extraction never crashes, it just returns empty

    with pytest.raises(ValueError):
        normalize_record(raw)  # price_text_to_gbp can't parse "" -> ValueError, caught upstream


def test_full_record_validates_against_schema():
    html = read_fixture("book_with_description.html")
    raw = extract_book_record(html, "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
                               "https://books.toscrape.com/catalogue/page-1.html")
    clean = normalize_record(raw)
    validated = validate_record(clean)
    assert validated.price_gbp == 51.77
    assert str(validated.product_url).startswith("https://")
