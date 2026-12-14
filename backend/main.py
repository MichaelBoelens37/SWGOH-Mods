"""FastAPI application entry point.

Run from the repo root:  uvicorn backend.main:app --reload
Interactive docs:        http://localhost:8000/docs
"""
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from starlette.middleware.base import BaseHTTPMiddleware

from backend.config import ALLOWED_ORIGINS
from backend.db import lifespan
from backend.routes import advisor, characters, profiles, squads
from backend.security import RateLimits, SlidingWindow, make_rate_limit_middleware, security_headers

log = logging.getLogger("api")

app = FastAPI(title="SWGOH Mod Tracker API", version="0.2.0", lifespan=lifespan)

# Middleware runs outermost-last-added: CORS -> security headers -> rate limit -> routes.
# Rate limiting sits INSIDE CORS on purpose, so a 429 still carries CORS headers and the browser can
# read it (otherwise it would surface as a confusing CORS error).
app.state.limiter = SlidingWindow()
app.add_middleware(BaseHTTPMiddleware, dispatch=make_rate_limit_middleware(app.state.limiter, RateLimits()))
app.add_middleware(BaseHTTPMiddleware, dispatch=security_headers)

# CORS: the frontend (localhost:5173 or github.io) is a different *origin* than this API
# (localhost:8000 or onrender.com). Browsers block JS from reading cross-origin responses unless
# the server says the requesting origin is allowed via the Access-Control-Allow-Origin header.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


@app.exception_handler(PyMongoError)
def database_error(request: Request, exc: PyMongoError):
    """Log the real error server-side (Render logs); never send DB internals to the browser."""
    log.exception("Database error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=503, content={"detail": "Database unavailable, try again shortly"})


@app.get("/api/health")
def health() -> dict:
    """Cheap liveness check. No DB call, so it's safe for wake-up pings and keep-alive crons."""
    return {"status": "ok"}


app.include_router(characters.router)
app.include_router(profiles.router)
app.include_router(squads.router)
app.include_router(advisor.router)
