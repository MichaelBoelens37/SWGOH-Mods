"""POST /api/profiles/{id}/advisor: "what should I do with this mod?"

Flow: validate the mod -> find candidates in squad-priority order -> rate the mod -> write the advice.
All of it is our own rules (backend/advisor.py): no external AI, no API key, instant and free.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from backend import advisor
from backend.db import get_db
from backend.routes.profiles import require_profile
from backend.schemas import AdvisorRequest, AdvisorResponse
from shared.mods import primaries_for_slot

router = APIRouter(prefix="/api/profiles/{profile_id}/advisor")


@router.post("", response_model=AdvisorResponse)
def ask_advisor(body: AdvisorRequest, profile_id: UUID, db=Depends(get_db)):
    if body.primary not in primaries_for_slot(body.slot):
        raise HTTPException(422, f"{body.primary!r} is not a possible {body.slot} primary")
    profile = require_profile(db, profile_id)

    squads = profile.get("squads") or []
    modded = profile.get("modded") or {}
    chars = {c["_id"]: c for c in db.characters.find(
        {"active": True, "hasBuild": True, "sets": body.set},
        {"name": 1, "sets": 1, "primaries": 1, "hasBuild": 1, "buildVersion": 1},
    )}
    candidates = advisor.find_candidates(body.set, body.slot, body.primary, squads, chars, modded)
    others = advisor.others_outside_squads(body.set, body.slot, body.primary, squads, chars, modded)
    advice = advisor.write_advice(body.model_dump(), candidates, others)
    return AdvisorResponse(candidates=candidates, others=others, advice=advice)
