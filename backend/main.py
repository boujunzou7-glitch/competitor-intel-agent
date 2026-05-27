from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.routes import router
from backend.core.config import PROJECT_DIR
from backend.storage import db

app = FastAPI(title="Competitor Intel Agent", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

db.init_db()
app.include_router(router, prefix="/api")
app.mount("/static", StaticFiles(directory=PROJECT_DIR / "frontend"), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PROJECT_DIR / "frontend" / "index.html")

