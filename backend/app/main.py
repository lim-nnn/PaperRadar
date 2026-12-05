import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.db.database import init_database
from app.api.routes import health, profile, papers, favorites, ai

@asynccontextmanager
async def lifespan(app):
    init_database()
    yield


app = FastAPI(title="PaperRadar API",
              description="个性化智能论文检索、分析与管理平台",
              version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
)

app.include_router(health.router, prefix="/api/v1")
app.include_router(profile.router, prefix="/api/v1")
app.include_router(papers.router, prefix="/api/v1")
app.include_router(favorites.router, prefix="/api/v1")
app.include_router(ai.router, prefix="/api/v1")

web_dir = os.getenv("PAPERRADAR_WEB_DIR")
if web_dir:
    app.mount("/", StaticFiles(directory=Path(web_dir), html=True), name="web")
else:
    @app.get("/")
    def root():
        return {"app": "PaperRadar", "docs": "/docs", "health": "/api/v1/health"}
