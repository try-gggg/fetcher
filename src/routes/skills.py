"""
skills.py — Skill routes for the fetcher API.

Endpoints
---------
GET /skills             — list registered skills
GET /skills/{skill_id}  — single skill
"""

from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query

from db_crud import get_skill_repo
from ..config import DB_PATH
from ..models import SkillListResponse, SkillRecord

router = APIRouter()


def _get_repo():
    return get_skill_repo(db_path=DB_PATH)


# ---------------------------------------------------------------------------
# GET /skills
# ---------------------------------------------------------------------------


@router.get(
    "",
    response_model=SkillListResponse,
    summary="List skills",
    description=(
        "Return a paginated list of registered skills. "
        "Use the `labels` parameter to filter by routing labels — "
        "supply a comma-separated list; any skill matching at least one label is included."
    ),
)
async def list_skills(
    labels: Optional[str] = Query(
        None,
        description=(
            "Comma-separated label filter. Returns skills that have at least one of the "
            "listed labels. Example: `labels=nlp,search`"
        ),
    ),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    offset: int = Query(0, ge=0, description="Number of records to skip (pagination)"),
) -> SkillListResponse:
    repo = _get_repo()
    try:
        total, items = repo.list(limit=limit, offset=offset)
    finally:
        repo.close()

    # Apply label filter (JSON array stored as text)
    if labels:
        filter_labels = {lbl.strip() for lbl in labels.split(",")}
        filtered = []
        for skill in items:
            skill_labels = set(_parse_json(skill.get("labels", "[]")))
            if filter_labels & skill_labels:
                filtered.append(skill)
        items = filtered
        total = len(items)

    # Parse JSON fields
    records = []
    for skill in items:
        skill["labels"] = _parse_json(skill.get("labels", "[]"))
        raw = skill.get("config_schema")
        if raw is None:
            raw = skill.get("config_json", "{}")
        skill["config_json"] = _parse_json(raw)
        records.append(SkillRecord(**{k: skill.get(k) for k in SkillRecord.model_fields}))

    return SkillListResponse(total=total, offset=offset, limit=limit, items=records)


# ---------------------------------------------------------------------------
# GET /skills/{skill_id}
# ---------------------------------------------------------------------------


@router.get(
    "/{skill_id}",
    response_model=SkillRecord,
    summary="Get skill",
    description="Fetch a single registered skill by its primary key.",
    responses={404: {"description": "Skill not found"}},
)
async def get_skill(skill_id: str) -> SkillRecord:
    repo = _get_repo()
    try:
        skill = repo.get(skill_id)
    finally:
        repo.close()

    if skill is None:
        raise HTTPException(status_code=404, detail=f"Skill {skill_id!r} not found")

    skill["labels"] = _parse_json(skill.get("labels", "[]"))
    raw = skill.get("config_schema")
    if raw is None:
        raw = skill.get("config_json", "{}")
    skill["config_json"] = _parse_json(raw)
    return SkillRecord(**{k: skill.get(k) for k in SkillRecord.model_fields})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _parse_json(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value
