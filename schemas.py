from pydantic import BaseModel, HttpUrl
from datetime import datetime

class ShortenRequest(BaseModel):
    url: HttpUrl
    custom_code: str | None = None  # optional vanity URL

class ShortenResponse(BaseModel):
    short_url: str
    code: str
    original_url: str

class URLStats(BaseModel):
    code: str
    original_url: str
    click_count: int
    created_at: datetime