"""FastAPI application entry point.

Run from the repo root:  uvicorn backend.main:app --reload
Interactive docs:        http://localhost:8000/docs
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import ALLOWED_ORIGINS

app = FastAPI(title="SWGOH Mod Tracker API", version="0.1.0")

# CORS: the frontend (localhost:5173 or github.io) is a different *origin* than this API
# (localhost:8000 or onrender.com). Browsers block JS from reading cross-origin responses unless
# the server says the requesting origin is allowed via the Access-Control-Allow-Origin header.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    """Cheap liveness check. No DB call, so it's safe for wake-up pings and keep-alive crons."""
    return {"status": "ok"}
