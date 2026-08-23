"""
Stage 4 (part 2): check it.

The schema IS the recipe -- a record that doesn't match it never reaches
books.json. It goes to errors.json with the reason instead.
"""
from typing import Optional

from pydantic import BaseModel, HttpUrl, field_validator


class BookRecord(BaseModel):
    title: str
    product_url: HttpUrl
    price_gbp: float
    price_text: str
    availability_text: str
    rating_text: str
    description: Optional[str] = None
    source_page: str
    fetched_at: str

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title is empty")
        return v

    @field_validator("price_gbp")
    @classmethod
    def price_not_negative(cls, v: float) -> float:
        if v < 0:
            raise ValueError(f"price_gbp is negative: {v}")
        return v

    @field_validator("product_url")
    @classmethod
    def url_is_https(cls, v):
        if str(v).startswith("http://"):
            raise ValueError("product_url must be https, not http")
        return v


def validate_record(record: dict) -> BookRecord:
    """Raises pydantic.ValidationError on a bad record -- caller decides what to do."""
    return BookRecord(**record)
