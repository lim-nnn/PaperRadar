from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB_DIR = ROOT / "data"
DB_PATH = DB_DIR / "paperradar.db"
SCHEMA = Path(__file__).resolve().parent / "schema.sql"

def init_database():
    DB_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        conn.execute("INSERT OR IGNORE INTO users (id, username) VALUES (1, 'demo')")
        conn.execute("""INSERT OR IGNORE INTO research_profiles
            (user_id, fields_json, keywords_json, date_range)
            VALUES (1, '["自然语言处理 NLP"]', '["large language model", "RAG"]', '30d')""")
        conn.commit()
    print(f"数据库初始化成功：{DB_PATH}")

if __name__ == "__main__":
    init_database()
