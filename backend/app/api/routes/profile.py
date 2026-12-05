import json
import sqlite3
from fastapi import APIRouter, Depends
from app.db.database import get_db
from app.schemas.paper import ProfileUpdate

router = APIRouter(prefix="/profile", tags=["用户研究兴趣"])

@router.get("")
def get_profile(db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT fields_json, keywords_json, date_range FROM research_profiles WHERE user_id=1").fetchone()
    if not row:
        return {"fields": [], "keywords": [], "date_range": "30d"}
    return {"fields": json.loads(row["fields_json"] or "[]"),
            "keywords": json.loads(row["keywords_json"] or "[]"),
            "date_range": row["date_range"]}

@router.put("")
def update_profile(payload: ProfileUpdate, db: sqlite3.Connection = Depends(get_db)):
    db.execute("""
        INSERT INTO research_profiles (user_id, fields_json, keywords_json, date_range, updated_at)
        VALUES (1, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id) DO UPDATE SET
          fields_json=excluded.fields_json, keywords_json=excluded.keywords_json,
          date_range=excluded.date_range, updated_at=CURRENT_TIMESTAMP
    """, (json.dumps(payload.fields, ensure_ascii=False),
          json.dumps(payload.keywords, ensure_ascii=False), payload.date_range))
    db.commit()
    return {"message": "研究兴趣已保存", "fields": payload.fields,
            "keywords": payload.keywords, "date_range": payload.date_range}
