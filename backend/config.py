"""Settings read from environment variables.

Locally they come from a git-ignored `.env` file at the repo root (loaded by python-dotenv).
On Render they come from the service's Environment settings. Code never hard-codes secrets.
"""
import os

from dotenv import load_dotenv

load_dotenv()  # no-op if there is no .env file (e.g. on Render)

# Comma-separated list of browser origins allowed to call this API.
# Default covers the Vite dev server so local development works with no .env at all.
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if o.strip()
]

# Not used until Phase 1/2 — read here so all config lives in one place.
MONGODB_URI = os.getenv("MONGODB_URI")
