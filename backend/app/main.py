"""Точка входа FastAPI-приложения AI AgentHub.

Запуск (из папки backend/):
    uvicorn app.main:app --host 127.0.0.1 --port 8000

Слушает только 127.0.0.1 (локально). При наличии собранного фронтенда
(frontend/dist) раздаёт его как статику; API — под /api.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config, db, seed
from .api import api_router

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


def create_app() -> FastAPI:
    app = FastAPI(title="AI AgentHub", version="0.1.0")

    # Локальная разработка: Vite dev-сервер (5173) обращается к API (8000).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    @app.on_event("startup")
    def _startup() -> None:
        db.migrate()
        seed.seed_if_empty()

    @app.get("/api/health")
    def health() -> dict:
        # Не содержит секретов; флаги нужны интерфейсу/мониторингу Railway.
        return {
            "status": "ok",
            "platform": "windows" if config.is_windows() else "linux",
            "demo": config.demo_mode(),
            "public": config.public_mode(),
            "data_dir": str(config.data_dir()),
        }

    # Раздача собранного фронтенда (если собран).
    if FRONTEND_DIST.is_dir():
        app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="static")

    return app


app = create_app()
