import httpx
import xml.etree.ElementTree as ET
from datetime import date
from app.services.discovery import arxiv_identifier

ARXIV_API = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"

async def search_arxiv(terms: list[str], limit: int, bounds) -> list[dict]:
    start, today = bounds
    query = " OR ".join(f'(ti:"{term}" OR abs:"{term}")' for term in terms)
    date_filter = f"submittedDate:[{start or date(1900, 1, 1):%Y%m%d}0000 TO {today:%Y%m%d}2359]"
    params = {
        "search_query": f"({query}) AND {date_filter}",
        "start": 0,
        "max_results": limit,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    headers = {"User-Agent": "PaperRadar/0.1 academic research project"}
    async with httpx.AsyncClient(timeout=25.0, headers=headers) as client:
        response = await client.get(ARXIV_API, params=params)
        response.raise_for_status()

    root = ET.fromstring(response.text)
    papers = []
    for entry in root.findall(f"{ATOM}entry"):
        def value(tag):
            node = entry.find(f"{ATOM}{tag}")
            return node.text.strip() if node is not None and node.text else ""

        raw_id = value("id")
        external_id = arxiv_identifier(raw_id)
        authors = []
        for author in entry.findall(f"{ATOM}author"):
            name = author.find(f"{ATOM}name")
            if name is not None and name.text:
                authors.append(name.text.strip())

        pdf_url = None
        for link in entry.findall(f"{ATOM}link"):
            if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
                pdf_url = link.attrib.get("href")
                break

        category = entry.find(f"{ARXIV}primary_category")
        papers.append({
            "source": "arxiv",
            "external_id": external_id,
            "title": " ".join(value("title").split()),
            "abstract": " ".join(value("summary").split()),
            "authors": authors,
            "published_at": value("published")[:10] or None,
            "venue": category.attrib.get("term", "") if category is not None else "",
            "doi": value("doi") or None,
            "url": raw_id,
            "pdf_url": pdf_url,
        })
    return papers
