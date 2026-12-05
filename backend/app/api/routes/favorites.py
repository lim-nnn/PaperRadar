import sqlite3
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from app.db.database import get_db
from app.services.paper_service import row_to_paper

router = APIRouter(prefix="/favorites", tags=["收藏"])

class FavoriteUpdate(BaseModel):
    status: Literal["unread", "reading", "read"] = "unread"
    note: str = Field(default="", max_length=5000)

@router.get("")
def list_favorites(db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("""
        SELECT p.*, f.status AS reading_status, f.note AS favorite_note
        FROM favorites f JOIN papers p ON p.id=f.paper_id
        WHERE f.user_id=1 ORDER BY f.created_at DESC
    """).fetchall()
    return {"items": [row_to_paper(row) for row in rows]}

@router.post("/{paper_id}")
def add_favorite(paper_id: int, payload: FavoriteUpdate | None = None,
                 db: sqlite3.Connection = Depends(get_db)):
    if not db.execute("SELECT id FROM papers WHERE id=?", (paper_id,)).fetchone():
        raise HTTPException(status_code=404, detail="论文不存在")
    status, note = (payload.status, payload.note) if payload else ("unread", "")
    db.execute("""
        INSERT INTO favorites (user_id, paper_id, status, note) VALUES (1, ?, ?, ?)
        ON CONFLICT(user_id, paper_id) DO NOTHING
    """, (paper_id, status, note))
    db.commit()
    saved = db.execute("SELECT status FROM favorites WHERE user_id=1 AND paper_id=?", (paper_id,)).fetchone()
    return {"message": "收藏成功", "paper_id": paper_id, "status": saved["status"]}


@router.put("/{paper_id}")
def update_favorite(paper_id: int, payload: FavoriteUpdate, db: sqlite3.Connection = Depends(get_db)):
    result = db.execute("""
        UPDATE favorites SET status=?, note=? WHERE user_id=1 AND paper_id=?
    """, (payload.status, payload.note, paper_id))
    if not result.rowcount:
        raise HTTPException(status_code=404, detail="这篇论文尚未收藏。")
    db.commit()
    return {"paper_id": paper_id, "reading_status": payload.status, "favorite_note": payload.note}

@router.delete("/{paper_id}")
def remove_favorite(paper_id: int, db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM favorites WHERE user_id=1 AND paper_id=?", (paper_id,))
    db.commit()
    return {"message": "已取消收藏", "paper_id": paper_id}
