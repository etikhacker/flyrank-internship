"""
The polite scraper -- FlyRank Backend Track, Week 5, A9.

Run:
    python -m src.main
    python -m src.main --inject-broken-url   # Stage 5 checkpoint: prove one bad page can't kill the run
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from src.extract import extract_book_record, find_book_links, find_next_page
from src.fetch import CACHE_DIR, FetchError, fetch_page, fetch_robots_txt
from src.normalize import normalize_record
from src.validate import validate_record

BASE_URL = "https://books.toscrape.com"
START_URL = "https://books.toscrape.com/catalogue/page-1.html"
CATALOGUE_PAGE_LIMIT = 3
FAKE_BOOK_URL = "https://books.toscrape.com/catalogue/this-book-does-not-exist_0000/index.html"

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def classify_target() -> None:
    """Stage 0: say out loud what we're about to do, and check robots.txt."""
    print(f"Target: {BASE_URL} -- a public sandbox built for scraping practice.")
    robots = fetch_robots_txt(BASE_URL)
    print("robots.txt check:")
    print(robots.strip()[:500] if robots.strip() else "no robots file found")
    print("Scope: first 3 catalogue pages only, ~60 books.")
    print("I will not reuse this code on another site without checking its rules and terms first.\n")


def discover_catalogue_pages(cache_hits: list) -> dict:
    """Stage 2: walk catalogue pages via the site's own 'next' link, collect unique book URLs.

    Returns {book_url: source_catalogue_page_url}, in discovery order, deduped.
    """
    book_to_source = {}
    url = START_URL
    pages_visited = 0
    total_discovered = 0
    while url and pages_visited < CATALOGUE_PAGE_LIMIT:
        html, was_cache_hit = fetch_page(url)
        cache_hits.append(was_cache_hit)
        pages_visited += 1
        for link in find_book_links(html, url):
            total_discovered += 1
            book_to_source.setdefault(link, url)  # keep first catalogue page that named it
        url = find_next_page(html, url)

    print(
        f"catalogue_pages={pages_visited} discovered={total_discovered} "
        f"unique_urls={len(book_to_source)}"
    )
    return book_to_source


def fetch_and_extract(book_to_source: dict, cache_hits: list, failed_pages: list) -> list:
    """Stage 3: visit every book page, return raw records. One bad page is logged and skipped."""
    raw_records = []
    for url, source_page in book_to_source.items():
        try:
            html, was_cache_hit = fetch_page(url)
        except FetchError as exc:
            print(f"FAILED     {url}  ({exc.reason})")
            failed_pages.append({"url": url, "reason": exc.reason})
            continue
        cache_hits.append(was_cache_hit)
        raw_records.append(extract_book_record(html, url, source_page))
    print(f"detail_pages={len(book_to_source)} extracted={len(raw_records)}")
    return raw_records


def normalize_and_validate(raw_records: list):
    """Stage 4: clean + schema-check every record. Bad ones go to errors, never to books.json."""
    valid, errors = [], []
    seen_urls = set()
    for raw in raw_records:
        try:
            clean_dict = normalize_record(raw)
            validated = validate_record(clean_dict)
        except (ValueError, ValidationError) as exc:
            errors.append({"product_url": raw.get("product_url"), "reason": str(exc)})
            continue

        url_str = str(validated.product_url)
        if url_str in seen_urls:
            continue  # idempotency: same canonical URL counts once
        seen_urls.add(url_str)
        valid.append(json.loads(validated.model_dump_json()))

    return valid, errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--inject-broken-url",
        action="store_true",
        help="Add one fake book URL on purpose, to prove a broken page can't kill the run.",
    )
    args = parser.parse_args()

    start_time = time.monotonic()
    start_time_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    classify_target()

    cache_hits, failed_pages = [], []
    book_to_source = discover_catalogue_pages(cache_hits)

    if args.inject_broken_url:
        book_to_source[FAKE_BOOK_URL] = START_URL
        print(f"(injected 1 deliberately broken URL: {FAKE_BOOK_URL})")

    raw_records = fetch_and_extract(book_to_source, cache_hits, failed_pages)
    valid, errors = normalize_and_validate(raw_records)

    (OUTPUT_DIR / "books.json").write_text(json.dumps(valid, indent=2), encoding="utf-8")
    (OUTPUT_DIR / "errors.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")

    duration = round(time.monotonic() - start_time, 2)
    report = {
        "start_time": start_time_iso,
        "duration_seconds": duration,
        "pages_fetched": len(cache_hits),
        "cache_hits": sum(cache_hits),
        "valid_records": len(valid),
        "invalid_records": len(errors),
        "failed_pages": len(failed_pages),
        "failed_page_details": failed_pages,
    }
    (OUTPUT_DIR / "run-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\n--- run report ---")
    print(json.dumps(report, indent=2))

    if len(valid) < 1:
        sys.exit(1)


if __name__ == "__main__":
    main()
