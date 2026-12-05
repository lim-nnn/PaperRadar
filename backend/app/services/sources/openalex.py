import httpx
from app.core.config import OPENALEX_MAILTO

OPENALEX_API = "https://api.openalex.org/works"

def reconstruct_abstract(index: dict | None) -> str:
    if not index:
        return ""
    positions = {}
    for word, indexes in index.items():
        for position in indexes:
            positions[position] = word
    if not positions:
        return ""
    return " ".join(positions[i] for i in sorted(positions))

async def search_openalex(terms: list[str], limit: int, bounds) -> list[dict]:
    start, today = bounds
    filters = [f"to_publication_date:{today}"]
    if start:
        filters.append(f"from_publication_date:{start}")
    query = " OR ".join(f'"{term}"' for term in terms)
    params = {"search": query, "per_page": limit, "filter": ",".join(filters)}
    if OPENALEX_MAILTO:
        params["mailto"] = OPENALEX_MAILTO
    headers = {"User-Agent": "PaperRadar/0.1 academic research project"}
    async with httpx.AsyncClient(timeout=25.0, headers=headers) as client:
        response = await client.get(OPENALEX_API, params=params)
        response.raise_for_status()
        payload = response.json()

    papers = []
    for item in payload.get("results", []):
        authors = []
        for authorship in item.get("authorships", []):
            name = (authorship.get("author") or {}).get("display_name")
            if name:
                authors.append(name)
        location = item.get("primary_location") or {}
        venue = (location.get("source") or {}).get("display_name", "")
        doi = item.get("doi")
        papers.append({
            "source": "openalex",
            "external_id": item.get("id", "").rstrip("/").split("/")[-1],
            "title": item.get("title") or "Untitled",
            "abstract": reconstruct_abstract(item.get("abstract_inverted_index")),
            "authors": authors,
            "published_at": item.get("publication_date"),
            "venue": venue,
            "doi": doi,
            "url": location.get("landing_page_url") or doi or item.get("id"),
            "pdf_url": location.get("pdf_url"),
        })
    return papers
