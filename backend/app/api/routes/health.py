from fastapi import APIRouter
from app.core.config import LLM_BACKEND, LLM_MODEL, llm_is_configured

router = APIRouter(tags=["系统"])

@router.get("/health")
def health():
    return {"status": "ok", "app": "PaperRadar",
            "llm_backend": LLM_BACKEND, "llm_model": LLM_MODEL,
            "llm_configured": llm_is_configured()}
