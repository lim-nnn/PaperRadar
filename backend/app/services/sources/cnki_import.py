from hashlib import sha256
from app.services.discovery import normalize_doi, safe_url

def normalize_cnki_record(payload) -> dict:
    title = " ".join(payload.title.split())
    authors = [author.strip() for author in payload.authors if author.strip()]
    doi = normalize_doi(payload.doi)
    url = safe_url(payload.url)
    if payload.doi and not doi:
        raise ValueError("DOI 格式无效。")
    if payload.url and not url:
        raise ValueError("原文链接须为有效的 HTTP 或 HTTPS 地址。")
    fingerprint = "\n".join([title, *authors, payload.published_at or ""]).casefold()
    external_id = doi or url or f"manual-{sha256(fingerprint.encode()).hexdigest()}"
    return {
        "source": "cnki",
        "external_id": external_id,
        "title": title,
        "abstract": payload.abstract.strip(),
        "authors": authors,
        "published_at": payload.published_at,
        "venue": payload.venue,
        "doi": doi,
        "url": url,
        "pdf_url": None,
    }
