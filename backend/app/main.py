from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import PROJECT_DIR, get_settings
from .db import init_db
from .routers import assistant, domains, health, history, index, interview, sources, tasks, tests


get_settings()
init_db()

app = FastAPI(title="Математический анализ: подготовка к экзамену")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(index.router)
app.include_router(sources.router)
app.include_router(domains.router)
app.include_router(tasks.router)
app.include_router(assistant.router)
app.include_router(tests.router)
app.include_router(interview.router)
app.include_router(history.router)


dist = PROJECT_DIR / "frontend" / "dist"
if dist.exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")


@app.get("/{full_path:path}")
def serve_frontend(full_path: str):
    index_html = dist / "index.html"
    requested = dist / full_path
    if dist.exists() and requested.is_file():
        return FileResponse(requested)
    if index_html.exists():
        return FileResponse(index_html)
    return {
        "message": "Backend запущен. Frontend еще не собран: выполните cd frontend && npm install && npm run build.",
        "api_docs": "/docs",
    }

