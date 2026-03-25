"""
sessions.py — Session routes for the fetcher API.

Endpoints
---------
GET /sessions              — list sessions with filters
GET /sessions/timeline     — sessions ordered by started_at with token/cost summary
GET /sessions/{session_id} — single session with full events_json + messages_json
"""

from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query

from db_crud import get_session_repo
from ..config import DB_PATH
from ..models import (
    SessionDetail,
    SessionListResponse,
    SessionTimelineResponse,
    TimelineSessionItem,
)

router = APIRouter()


def _get_repo():
    return get_session_repo(db_path=DB_PATH)


# ---------------------------------------------------------------------------
# GET /sessions/timeline  (must be defined BEFORE /{session_id} to avoid clash)
# ---------------------------------------------------------------------------


@router.get(
    "/timeline",
    response_model=SessionTimelineResponse,
    summary="Session timeline",
    description=(
        "Return all sessions ordered by `started_at` ascending, with a token-usage "
        "and cost summary per session. Heavy blob columns (`events_json`, `messages_json`) "
        "are excluded to keep the response compact."
    ),
)
async def sessions_timeline(
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of sessions to return"),
    offset: int = Query(0, ge=0, description="Number of sessions to skip (pagination)"),
) -> SessionTimelineResponse:
    repo = _get_repo()
    try:
        total, items = repo.list(limit=limit, offset=offset, include_deleted=True)
    finally:
        repo.close()

    # Sort by started_at (ascending, None last)
    items.sort(key=lambda s: s.get("started_at") or "")

    timeline = [
        TimelineSessionItem(
            session_id=s["session_id"],
            agent_id=s.get("agent_id"),
            started_at=s.get("started_at"),
            last_updated_at=s.get("last_updated_at"),
            origin_provider=s.get("origin_provider"),
            total_tokens_input=s.get("total_tokens_input"),
            total_tokens_output=s.get("total_tokens_output"),
            total_tokens_cache_read=s.get("total_tokens_cache_read"),
            total_tokens_cache_write=s.get("total_tokens_cache_write"),
            total_cost=s.get("total_cost"),
            message_count=s.get("message_count"),
            models_used=_parse_json(s.get("models_used", "[]")),
        )
        for s in items
    ]

    return SessionTimelineResponse(total=total, offset=offset, limit=limit, items=timeline)


# ---------------------------------------------------------------------------
# GET /sessions
# ---------------------------------------------------------------------------


@router.get(
    "",
    response_model=SessionListResponse,
    summary="List sessions",
    description=(
        "Return a paginated list of sessions. Heavy blob columns "
        "(`events_json`, `messages_json`) are excluded from list results — "
        "fetch a single session by ID to get the full detail."
    ),
)
async def list_sessions(
    agent_id: Optional[str] = Query(
        None, description="Filter by agent ID (exact match)"
    ),
    origin_provider: Optional[str] = Query(
        None, description="Filter by LLM provider, e.g. 'anthropic' or 'openai'"
    ),
    is_deleted: Optional[int] = Query(
        None, ge=0, le=1, description="Filter by soft-delete flag: 0 = active, 1 = deleted"
    ),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    offset: int = Query(0, ge=0, description="Number of records to skip (pagination)"),
) -> SessionListResponse:
    repo = _get_repo()

    # Determine whether any Python-side filters are needed.
    # - agent_id is handled at the DB layer by repo.list().
    # - is_deleted=0 (active only) is handled at DB layer via include_deleted=False.
    # - is_deleted=1 (deleted only) and origin_provider require post-fetch filtering.
    needs_python_filter = origin_provider is not None or is_deleted == 1

    # When is_deleted is None we want both active and deleted rows so we can
    # honour whatever the caller asked for; when is_deleted=0 the DB layer
    # already filters correctly with include_deleted=False.
    include_deleted = is_deleted != 0  # True when is_deleted is None or 1

    try:
        if needs_python_filter:
            # Fetch the full (unpaginated) matching set so we can filter in
            # Python and compute the correct total before slicing the page.
            # Using limit=10_000 is a safe upper bound; sessions tables are not
            # expected to reach that size in practice.
            _FETCH_ALL = 10_000
            _, all_items = repo.list(
                agent_id=agent_id,
                limit=_FETCH_ALL,
                offset=0,
                include_deleted=include_deleted,
            )

            # Apply Python-side filters
            if origin_provider is not None:
                all_items = [s for s in all_items if s.get("origin_provider") == origin_provider]
            if is_deleted is not None:
                all_items = [s for s in all_items if s.get("is_deleted") == is_deleted]

            total = len(all_items)
            items = all_items[offset : offset + limit]
        else:
            # All active filters are handled at the DB layer — pagination and
            # total are both accurate.
            total, items = repo.list(
                agent_id=agent_id,
                limit=limit,
                offset=offset,
                include_deleted=include_deleted,
            )
    finally:
        repo.close()

    # Strip large blobs; parse JSON arrays for list output
    from ..models import SessionSummary
    summaries = []
    for s in items:
        s2 = {k: v for k, v in s.items() if k not in ("events_json", "messages_json")}
        s2["models_used"] = _parse_json(s2.get("models_used", "[]"))
        s2["providers_used"] = _parse_json(s2.get("providers_used", "[]"))
        summaries.append(SessionSummary(**{k: s2.get(k) for k in SessionSummary.model_fields}))

    return SessionListResponse(total=total, offset=offset, limit=limit, items=summaries)


# ---------------------------------------------------------------------------
# GET /sessions/{session_id}
# ---------------------------------------------------------------------------


@router.get(
    "/{session_id}",
    response_model=SessionDetail,
    summary="Get session",
    description=(
        "Fetch a single session by its primary key. "
        "Returns the full row including parsed `events_json` and `messages_json` blobs."
    ),
    responses={
        404: {"description": "Session not found"},
    },
)
async def get_session(session_id: str) -> SessionDetail:
    repo = _get_repo()
    try:
        session = repo.get(session_id)
    finally:
        repo.close()

    if session is None:
        raise HTTPException(status_code=404, detail=f"Session {session_id!r} not found")

    session["events_json"] = _parse_json(session.get("events_json", "[]"))
    session["messages_json"] = _parse_json(session.get("messages_json", "[]"))
    session["models_used"] = _parse_json(session.get("models_used", "[]"))
    session["providers_used"] = _parse_json(session.get("providers_used", "[]"))
    return SessionDetail(**{k: session.get(k) for k in SessionDetail.model_fields})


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
