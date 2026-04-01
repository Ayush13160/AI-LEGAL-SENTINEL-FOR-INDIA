"""
AI Legal Sentinel — FastAPI Backend Application
Serves the frontend and provides AI-powered contract analysis APIs.
"""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.routers import analyze, chat, rules, translate
from backend.services.ollama_client import check_health

# ─── Logging ───
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─── App Setup ───
app = FastAPI(
    title="AI Legal Sentinel",
    description="AI-powered contract analysis for Indian freelancers",
    version="1.0.0",
)

# ─── CORS — allow frontend to call API ───
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Mount Routers ───
app.include_router(analyze.router)
app.include_router(chat.router)
app.include_router(rules.router)
app.include_router(translate.router)


# ─── Health Check ───
@app.get("/health")
async def health():
    """Check server and Ollama status."""
    ollama_status = await check_health()
    return {
        "status": "ok",
        "server": "running",
        "ollama": ollama_status,
    }


# ─── Serve Frontend ───
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"


@app.get("/")
async def serve_frontend():
    """Serve the main frontend page."""
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {"message": "AI Legal Sentinel API is running. Frontend not found at /frontend/index.html"}


# Mount static files if frontend directory exists
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


# ─── Startup Event ───
@app.on_event("startup")
async def startup():
    logger.info("=" * 60)
    logger.info("  AI Legal Sentinel — Backend Starting")
    logger.info("=" * 60)

    health = await check_health()
    if health.get("ollama_running"):
        logger.info(f"✅ Ollama is running. Models: {health['models']}")
        if health.get("mistral_available"):
            logger.info("✅ Mistral model is available")
        else:
            logger.warning("⚠️  Mistral model not found. Run: ollama pull mistral")
    else:
        logger.warning("⚠️  Ollama is not running. Start it with: ollama serve")

    logger.info(f"📁 Frontend directory: {FRONTEND_DIR}")
    logger.info(f"🌐 Open http://localhost:8000 in your browser")
    logger.info("=" * 60)
