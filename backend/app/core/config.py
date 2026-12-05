import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env", override=False)

LLM_BACKEND = os.getenv("LLM_BACKEND", "openai")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-flash")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
OPENALEX_MAILTO = os.getenv("OPENALEX_MAILTO", "")
PAPERRADAR_SEMANTIC = os.getenv("PAPERRADAR_SEMANTIC", "").lower() in {"1", "true", "yes"}
BGE_MODEL = os.getenv("BGE_MODEL", "BAAI/bge-m3")

def llm_is_configured() -> bool:
    return bool(LLM_API_KEY.strip())
