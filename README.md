# The polite scraper — FlyRank Backend Track, W5, A9

A small, polite scraping pipeline for [Books to Scrape](https://books.toscrape.com):
fetch → extract → normalize → validate → store → report.

## Target classification (Stage 0)

- **Site:** `books.toscrape.com`
- **Why:** it's a public sandbox built by the maintainers of Scrapy specifically for
  people to practise scraping on. Its own homepage states this directly.
- **Scope:** the first 3 catalogue pages only (~60 books), followed once each to their
  detail page.
- **robots.txt result:** no robots file found (status 404)
- Why this is appropriate: low request volume, a sandbox with no real users behind it,
  and an honest, identifying user-agent on every request.

**I will not reuse this code on another site without checking its rules and terms first.**

## Run it

\`\`\`bash
python -m venv venv && source venv/bin/activate   # optional but recommended
pip install -r requirements.txt
python -m src.main
\`\`\`

This produces:
- `output/books.json` — 60 validated, unique records
- `output/errors.json` — any records that failed schema validation, with a reason
- `output/run-report.json` — counts and timing for the run

Run it a second time and `books.json` will still have exactly 60 records (idempotent),
and most requests will report `CACHE HIT` instead of `FETCH`.

To prove Stage 5 (a broken page can't kill the run):

\`\`\`bash
python -m src.main --inject-broken-url
\`\`\`

Run the offline parser tests (no network needed):

\`\`\`bash
python -m pytest tests/ -v
\`\`\`

## Lane & install

Python 3.10+. Dependencies: `requests`, `beautifulsoup4` (Beautiful Soup), `pydantic`,
`pytest`. Install with `pip install -r requirements.txt`.

## Record schema

Raw record (Stage 3, one per book):

\`\`\`json
{
  "title": "A Light in the Attic",
  "product_url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
  "price_text": "£51.77",
  "availability_text": "In stock (22 available)",
  "rating_text": "Three",
  "description": "...",
  "source_page": "https://books.toscrape.com/catalogue/page-1.html",
  "fetched_at": "2026-08-06T10:00:00Z"
}
\`\`\`

Validated record (Stage 4, adds `price_gbp` and is checked against a Pydantic model
before it's allowed into `books.json`):

- `title: str` — non-empty
- `product_url: HttpUrl` — must be `https://`, this is the record's canonical identity
- `price_gbp: float` — non-negative, parsed from `price_text`
- `price_text, availability_text, rating_text: str`
- `description: str | None`
- `source_page: str` — which catalogue page this book was discovered on (provenance)
- `fetched_at: str` — UTC timestamp (provenance)

A record that fails any of these checks goes to `errors.json` with the reason instead
of `books.json`.

## Politeness rules

- **User-agent:** every real request sends `FlyRankInternshipA9/1.0
  (+https://github.com/etikhacker/flyrank-internship)`.
- **Delay:** at least 500ms between real requests to the site. Cached pages need no
  delay — they never leave your machine.
- **Timeout:** every request gives up after 10 seconds.
- **Status checks:** only `200` is treated as success. `404`/`403` are never retried
  (they're answers, not glitches); `5xx`/timeouts get one retry.
- **Cache:** every fetched page is saved to `cache/` (gitignored) and re-read from
  there on subsequent runs, so the site is asked once per page, not fifty times a night.

## Sample run report

\`\`\`json
{
  "start_time": "2026-08-23T07:12:09Z",
  "duration_seconds": 41.84,
  "pages_fetched": 63,
  "cache_hits": 22,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 0,
  "failed_page_details": []
}
\`\`\`

## Why no browser was needed

The data this pipeline needs (`title`, `price`, `availability`, `rating`, `description`)
is already present in the HTML the server sends on first response — there's no
JavaScript rendering step that adds it later. Viewing page source (not "inspect
element") confirms this. A headless browser would add real cost (memory, startup time,
a much slower request cycle) for zero extra data, so a plain HTTP client is the right
tool here.

## Ethics note

Use an official API when one exists instead of scraping. Never bypass logins,
paywalls, CAPTCHAs, or a site telling you no. Collect only the fields you actually
need, identify yourself honestly in every request, and don't hammer a server just
because you can. This project only ever touches a sandbox built for this exact
purpose — the code is not a general-purpose scraper and shouldn't be pointed at
another site without re-checking that site's own rules first.

## One honest limitation

Retries here are intentionally simple — one retry with a flat 1-second wait on `5xx`
and network errors, no exponential backoff or `Retry-After` handling. That's next
week's assignment (A16), not this one.

## Project layout

\`\`\`
scraper/
├── README.md
├── requirements.txt
├── .gitignore
├── src/
│   ├── fetch.py         # Stage 1: polite fetch + cache
│   ├── extract.py       # Stage 2-3: catalogue crawl + raw field extraction
│   ├── normalize.py     # Stage 4a: price_text -> price_gbp
│   ├── validate.py      # Stage 4b: Pydantic schema
│   └── main.py          # Orchestrates every stage + writes reports
├── tests/
│   ├── test_parser.py   # 9 offline unit tests
│   └── fixtures/        # Saved HTML snippets, no network needed to test
├── cache/                # gitignored — saved HTML pages
└── output/
    ├── books.json
    ├── errors.json
    └── run-report.json
\`\`\`