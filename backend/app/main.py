from pathlib import Path
import threading
from dotenv import load_dotenv

# Ensure environment variables are loaded regardless of current working directory
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.routes import process
from app.rag.rag import get_embedding_model
from app.services.visual_embeddings import get_siglip2


app = FastAPI(
    title="ReelVault API",
    description="AI-powered Instagram Reel Processing and Search",
    version="1.0.0"
)

# Serve downloaded videos and extracted frames statically
downloads_dir = Path(__file__).resolve().parent.parent / "downloads"
downloads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/downloads", StaticFiles(directory=str(downloads_dir)), name="downloads")

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Routers
app.include_router(
    process.router,
    prefix="/reels",
    tags=["Reel Processing"]
)


# Root Endpoint
@app.get("/")
async def root():
    return {
        "status": "success",
        "message": "ReelVault Backend is Running"
    }


# Health Check
@app.get("/health")
async def health_check():
    return {
        "status": "healthy"
    }


@app.on_event("startup")
def warm_up_search_model():
    """Pre-load local embedding models in background threads so first search is instant."""
    threading.Thread(target=get_embedding_model, daemon=True).start()
    threading.Thread(target=get_siglip2, daemon=True).start()
