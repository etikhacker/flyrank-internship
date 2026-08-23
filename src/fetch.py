"""
Stage 1: Fetch once, cache once.

A single function, fetch_page(), is the only thing in this whole project
allowed to talk to the network. Everything else reads from cache.
"""
import hashlib
import time
from pathlib import Path
from typing import Tuple

import requests

USER_AGENT = "FlyRankInternshipA9/1.0 (+https://github.com/etikhacker/flyrank-internship)"
TIMEOUT_SECONDS = 10
MIN_DELAY_SECONDS = 0.5
RETRYABLE_STATUS = {500, 502, 503, 504}

CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)

_last_request_time = 0.0


def _cache_path_for(url: str) -> Path:
    """Turn a URL into a stable cache filename."""
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    # keep a readable hint in the filename, then the hash for uniqueness
    tail = url.rstrip("/").split("/")[-1] or "index"
    safe_tail = "".join(c if c.isalnum() or c in ".-_" else "_" for c in tail)[:60]
    return CACHE_DIR / f"{safe_tail}-{digest}.html"


def _respect_delay() -> None:
    """Never hit the real site more than twice a second."""
    global _last_request_time
    elapsed = time.monotonic() - _last_request_time
    if elapsed < MIN_DELAY_SECONDS:
        time.sleep(MIN_DELAY_SECONDS - elapsed)
    _last_request_time = time.monotonic()


def fetch_page(url: str, use_cache: bool = True, max_retries: int = 1) -> Tuple[str, bool]:
    """
    Fetch a URL, politely.

    Returns (html, was_cache_hit).
    Raises FetchError if the page could not be retrieved after retries.
    Never retries 404 or 403 -- those are answers, not glitches.
    """
    cache_path = _cache_path_for(url)

    if use_cache and cache_path.exists():
        html = cache_path.read_text(encoding="utf-8")
        print(f"CACHE HIT  {url}  ({len(html)} bytes)")
        return html, True

    attempt = 0
    last_error = None
    while attempt <= max_retries:
        attempt += 1
        _respect_delay()
        try:
            response = requests.get(
                url,
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            last_error = f"network error: {exc}"
            if attempt <= max_retries:
                time.sleep(1)
                continue
            raise FetchError(url, last_error)

        if response.status_code == 200:
            html = response.text
            cache_path.write_text(html, encoding="utf-8")
            print(f"FETCH      {url}  status=200  ({len(html)} bytes)")
            return html, False

        if response.status_code in (404, 403):
            # An answer, not a glitch. Do not retry.
            raise FetchError(url, f"status {response.status_code} (not retried)")

        last_error = f"status {response.status_code}"
        if response.status_code in RETRYABLE_STATUS and attempt <= max_retries:
            time.sleep(1)
            continue

        raise FetchError(url, last_error)

    raise FetchError(url, last_error or "unknown error")


class FetchError(Exception):
    """Raised when a page could not be fetched after respecting retry rules."""

    def __init__(self, url: str, reason: str):
        self.url = url
        self.reason = reason
        super().__init__(f"Failed to fetch {url}: {reason}")


def fetch_robots_txt(base_url: str) -> str:
    """One-off, unpoliced request for Stage 0's classification check."""
    robots_url = base_url.rstrip("/") + "/robots.txt"
    try:
        response = requests.get(
            robots_url,
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code == 200:
            return response.text
        return f"no robots file found (status {response.status_code})"
    except requests.RequestException as exc:
        return f"no robots file found (request failed: {exc})"
