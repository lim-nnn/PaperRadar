from pydantic import BaseModel, Field
from typing import Literal

DateRange = Literal["7d", "30d", "90d", "all"]
PaperSource = Literal["arxiv", "openalex", "cnki"]

class SearchRequest(BaseModel):
    query: str = Field(default="", max_length=200)
    source: Literal["all", "arxiv", "openalex", "cnki"] = "all"
    limit: int = Field(default=20, ge=1, le=50)
    date_range: DateRange | None = None
    page: int = Field(default=1, ge=1)
    page_size: int | None = Field(default=None, ge=1, le=100)


class PaperMatch(BaseModel):
    term: str
    field: Literal["title", "abstract"]


class PaperMetadata(BaseModel):
    id: int
    source: PaperSource
    external_id: str
    title: str
    abstract: str
    authors: list[str]
    published_at: str | None
    venue: str
    doi: str | None
    url: str | None
    pdf_url: str | None
    created_at: str
    sources: list[PaperSource] = Field(default_factory=list)
    relevance: int | None = None
    matches: list[PaperMatch] = Field(default_factory=list)

class ProfileUpdate(BaseModel):
    fields: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    date_range: DateRange = "30d"

class CNKIImport(BaseModel):
    title: str = Field(min_length=1, max_length=1000)
    abstract: str = ""
    authors: list[str] = Field(default_factory=list)
    published_at: str | None = None
    venue: str = ""
    doi: str | None = None
    url: str | None = None
