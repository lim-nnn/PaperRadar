import json
from app.services.discovery import safe_url

def upsert_papers(conn, papers: list[dict]) -> list[int]:
    ids = []
    for paper in papers:
        source = paper.get("source", "unknown")
        external_id = paper.get("external_id") or paper.get("url") or paper.get("title")
        conn.execute("""
            INSERT INTO papers
            (source, external_id, title, abstract, authors_json, published_at,
             venue, doi, url, pdf_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source, external_id) DO UPDATE SET
              title=excluded.title,
              abstract=CASE WHEN excluded.abstract <> '' THEN excluded.abstract ELSE papers.abstract END,
              authors_json=excluded.authors_json,
              published_at=COALESCE(excluded.published_at, papers.published_at),
              venue=CASE WHEN excluded.venue <> '' THEN excluded.venue ELSE papers.venue END,
              doi=COALESCE(excluded.doi, papers.doi),
              url=COALESCE(excluded.url, papers.url),
              pdf_url=COALESCE(excluded.pdf_url, papers.pdf_url)
        """, (
            source, external_id, paper.get("title", "Untitled"), paper.get("abstract", ""),
            json.dumps(paper.get("authors", []), ensure_ascii=False), paper.get("published_at"),
            paper.get("venue", ""), paper.get("doi"), paper.get("url"), paper.get("pdf_url")
        ))
        row = conn.execute("SELECT id FROM papers WHERE source=? AND external_id=?",
                           (source, external_id)).fetchone()
        if row:
            ids.append(row["id"])
    conn.commit()
    return ids

def row_to_paper(row) -> dict:
    item = dict(row)
    try:
        item["authors"] = json.loads(item.pop("authors_json", "[]") or "[]")
    except json.JSONDecodeError:
        item["authors"] = []
    item["url"] = safe_url(item.get("url"))
    item["pdf_url"] = safe_url(item.get("pdf_url"))
    return item
