"""
Stage 4 (part 1): clean it.

Raw strings in, a dict with both raw and clean fields out.
Raises ValueError (with a human reason) when a value can't be cleaned --
main.py catches that and routes the record to errors.json.
"""
import re

PRICE_PATTERN = re.compile(r"[\d,]+\.?\d*")


def price_text_to_gbp(price_text: str) -> float:
    """'£51.77' -> 51.77. Raises ValueError if no number is found."""
    match = PRICE_PATTERN.search(price_text or "")
    if not match:
        raise ValueError(f"could not parse a number out of price_text={price_text!r}")
    return float(match.group().replace(",", ""))


def normalize_record(raw: dict) -> dict:
    """
    Add price_gbp to a raw record, keeping price_text alongside it.
    Everything else passes through unchanged -- normalization here is
    just the one field that actually needs converting.
    """
    price_gbp = price_text_to_gbp(raw["price_text"])
    return {**raw, "price_gbp": price_gbp}
