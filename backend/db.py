from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from pymongo import MongoClient

from backend.config import MONGODB_URI

DB_NAME = "swgoh"


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not MONGODB_URI:
        raise RuntimeError("MONGODB_URI is not set (.env locally, Environment settings on Render)")
    client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=10_000)
    app.state.db = client[DB_NAME]
    yield
    client.close()


def get_db(request: Request):
    """FastAPI dependency: `db = Depends(get_db)` in a route signature."""
    return request.app.state.db
