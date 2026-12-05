import asyncio
import sqlite3
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.routes.profile import get_profile
from app.core.config import PAPERRADAR_SEMANTIC
from app.db.database import get_db
from app.schemas.paper import SearchRequest, CNKIImport, PaperMetadata
from app.services.discovery import clean_record, date_bounds, identity_keys, rank_records, search_terms
from app.services.sources.arxiv import search_arxiv
from app.services.sources.openalex import search_openalex
from app.services.sources.cnki_import import normalize_cnki_record
from app.services.paper_service import upsert_papers, row_to_paper
from app.services.recommendations import semantic_rank

router = APIRouter(prefix="/papers", tags=["论文"])
logger = logging.getLogger(__name__)

@router.post("/search")
async def search_papers(payload: SearchRequest, db: sqlite3.Connection = Depends(get_db)):
    query = payload.query.strip()
    profile = get_profile(db)
    terms = search_terms([], [query]) if query else search_terms(profile["fields"], profile["keywords"])
    if not terms:
        raise HTTPException(status_code=422, detail="请输入检索关键词，或先保存研究兴趣。")
    date_range = payload.date_range or (profile["date_range"] if not query else "all")
    bounds = date_bounds(date_range if date_range in ("7d", "30d", "90d", "all") else "all")

    providers = {"arxiv": search_arxiv, "openalex": search_openalex}
    names = ["arxiv", "openalex", "cnki"] if payload.source == "all" else [payload.source]
    jobs = {name: providers[name](terms, payload.limit, bounds) for name in names if name in providers}
    results = await asyncio.gather(*jobs.values(), return_exceptions=True)
    candidates, errors = [], []
    for name, result in zip(jobs, results):
        if isinstance(result, Exception):
            errors.append({"source": name, "message": "暂时无法获取论文，请稍后重试"})
        else:
            candidates.extend(cleaned for record in result if (cleaned := clean_record(record, bounds)))
    ids = upsert_papers(db, candidates) if candidates else []
    records = []
    if ids:
        marks = ",".join("?" for _ in ids)
        rows = db.execute(f"SELECT * FROM papers WHERE id IN ({marks})", ids)
        records.extend(row_to_paper(row) for row in rows)
    if "cnki" in names:
        records.extend(row_to_paper(row) for row in db.execute("SELECT * FROM papers WHERE source='cnki'"))
    favorite_ids = {row["paper_id"] for row in db.execute("SELECT paper_id FROM favorites WHERE user_id=1")}
    ranked = rank_records(records, terms, bounds, favorite_ids)
    page_size = payload.page_size or max(len(ranked), 1)
    offset = (payload.page - 1) * page_size
    items = ranked[offset:offset + page_size]
    return {"query": query, "terms": terms, "requested_sources": names, "date_range": date_range,
            "count": len(items), "total": len(ranked), "page": payload.page, "page_size": page_size,
            "items": [PaperMetadata.model_validate(item) for item in items], "errors": errors}

@router.get("")
def list_papers(q: str | None = None, source: str | None = None,
                limit: int = Query(default=30, ge=1, le=100),
                offset: int = Query(default=0, ge=0),
                db: sqlite3.Connection = Depends(get_db)):
    clauses, params = [], []
    if q:
        clauses.append("(title LIKE ? OR abstract LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])
    if source:
        clauses.append("source=?"); params.append(source)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = db.execute("SELECT * FROM papers" + where, params)
    favorite_ids = {row["paper_id"] for row in db.execute("SELECT paper_id FROM favorites WHERE user_id=1")}
    items = rank_records((row_to_paper(row) for row in rows), [], date_bounds("all"), favorite_ids)
    return {"total": len(items), "items": items[offset:offset + limit]}

@router.get("/recommendations")
def recommendations(db: sqlite3.Connection = Depends(get_db)):
    profile = get_profile(db)
    terms = search_terms(profile["fields"], profile["keywords"])
    items = []
    mode = "keywords"
    if terms:
        date_range = profile["date_range"]
        bounds = date_bounds(date_range if date_range in ("7d", "30d", "90d", "all") else "30d")
        rows = db.execute("SELECT * FROM papers ORDER BY published_at DESC, id DESC")
        candidates = rank_records((row_to_paper(row) for row in rows), [], bounds)[:100]
        if candidates and PAPERRADAR_SEMANTIC:
            try:
                items = semantic_rank(candidates, terms, 8)
                mode = "semantic"
            except Exception:
                logger.warning("Semantic recommendation unavailable; using keyword ranking")
        if mode == "keywords":
            items = rank_records(candidates, terms, bounds)[:8]
    return {"mode": mode, "terms": terms, "items": items}


@router.get("/{paper_id}", response_model=PaperMetadata)
def get_paper(paper_id: int, db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT * FROM papers WHERE id=?", (paper_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="论文不存在")
    paper = row_to_paper(row)
    return {**paper, "sources": [paper["source"]]}

@router.post("/import/cnki")
def import_cnki(payload: CNKIImport, db: sqlite3.Connection = Depends(get_db)):
    try:
        record = normalize_cnki_record(payload)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    record = clean_record(record, date_bounds("all"))
    if not record:
        raise HTTPException(status_code=422, detail="请输入有效的论文标题和发表日期，日期不能晚于今天。")
    keys = identity_keys(record)
    for row in db.execute("SELECT * FROM papers WHERE source='cnki' ORDER BY id"):
        existing = clean_record(row_to_paper(row), date_bounds("all"))
        if existing and keys & identity_keys(existing):
            record["external_id"] = existing["external_id"]
            break
    paper_id, = upsert_papers(db, [record])
    return {"message": "知网题录导入成功", "paper_id": paper_id}
