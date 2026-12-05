from pathlib import Path
import os
import sqlite3

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.getenv("PAPERRADAR_DATA_DIR", str(ROOT / "data")))
DB_PATH = DATA_DIR / "paperradar.db"
SCHEMA_PATH = ROOT / "backend" / "schema.sql"

def init_database():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.execute("INSERT OR IGNORE INTO users (id, username) VALUES (1, 'demo')")
        conn.execute("""INSERT OR IGNORE INTO research_profiles
            (user_id, fields_json, keywords_json, date_range)
            VALUES (1, '["自然语言处理 NLP"]', '["large language model", "RAG"]', '30d')""")
        conn.commit()

def get_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()
