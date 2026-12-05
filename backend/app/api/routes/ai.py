import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.core.config import LLM_MODEL, llm_is_configured
from app.db.database import get_db
from app.services.ai_service import Comparison, Insights, analyze_metadata, test_deepseek_connection

router = APIRouter(prefix="/ai", tags=["AI 服务"])

@router.get("/status")
def ai_status():
    return {"configured": llm_is_configured(), "model": LLM_MODEL}

@router.post("/test")
async def test_ai():
    try:
        message = await test_deepseek_connection()
        return {"success": True, "model": LLM_MODEL, "message": message}
    except Exception as exc:
        raise HTTPException(status_code=502, detail="DeepSeek 调用失败，请检查本地配置或稍后重试。") from exc


class CompareRequest(BaseModel):
    paper_ids: list[int] = Field(min_length=2, max_length=3)


def require_paper(db, paper_id):
    row = db.execute("SELECT id, title, abstract FROM papers WHERE id=?", (paper_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="论文不存在")
    return dict(row)


async def generate(records, schema):
    if not llm_is_configured():
        raise HTTPException(status_code=503, detail="请先在后端配置 DeepSeek。")
    try:
        return await analyze_metadata(records, schema)
    except Exception as error:
        raise HTTPException(status_code=502, detail="DeepSeek 暂时无法生成有效结果，请稍后重试。") from error


@router.get("/papers/{paper_id}")
def saved_analysis(paper_id: int, db: sqlite3.Connection = Depends(get_db)):
    require_paper(db, paper_id)
    row = db.execute(
        "SELECT * FROM paper_analyses WHERE paper_id=? ORDER BY id DESC LIMIT 1",
        (paper_id,),
    ).fetchone()
    return {"analysis": dict(row) if row else None}


@router.post("/papers/{paper_id}")
async def create_analysis(paper_id: int, db: sqlite3.Connection = Depends(get_db)):
    paper = require_paper(db, paper_id)
    if not paper["abstract"].strip():
        raise HTTPException(status_code=422, detail="题录没有摘要，无法生成有依据的解读。")
    analysis = await generate([paper], Insights)
    values = analysis.model_dump()
    db.execute("""
        INSERT INTO paper_analyses (paper_id, model, summary, background, method, innovation, results, limitations)
        VALUES (:paper_id, :model, :summary, :background, :method, :innovation, :results, :limitations)
    """, {"paper_id": paper_id, "model": LLM_MODEL, **values})
    db.commit()
    return {"analysis": {**values, "model": LLM_MODEL}}


@router.post("/compare")
async def compare_papers(payload: CompareRequest, db: sqlite3.Connection = Depends(get_db)):
    if len(set(payload.paper_ids)) != len(payload.paper_ids):
        raise HTTPException(status_code=422, detail="请选择 2 至 3 篇不同论文。")
    records = [require_paper(db, paper_id) for paper_id in payload.paper_ids]
    if any(not paper["abstract"].strip() for paper in records):
        raise HTTPException(status_code=422, detail="参与对比的论文均需有摘要。")
    comparison = await generate(records, Comparison)
    indexes = {paper.id: paper for paper in comparison.papers}
    if len(comparison.papers) != len(records) or set(indexes) != set(payload.paper_ids):
        raise HTTPException(status_code=502, detail="模型返回的论文编号不完整，请重新对比。")
    return {"model": LLM_MODEL, "synthesis": comparison.synthesis,
            "papers": [{**indexes[record["id"]].model_dump(), "title": record["title"]} for record in records]}
