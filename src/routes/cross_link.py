"""
cross_link.py — Cross-link routes for the fetcher API.

Endpoints
---------
GET /cross-link/{workflow_run_id} — workflow run + all sessions overlapping in time
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException

from db_crud import get_state_repo, get_session_repo
from ..config import DB_PATH
from ..models import CrossLinkResponse

router = APIRouter()


def _parse_dt(s: Optional[str]) -> Optional[datetime]:
    """Parse ISO-8601 datetime string, return None if invalid."""
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# GET /cross-link/{workflow_run_id}
# ---------------------------------------------------------------------------


@router.get(
    "/{workflow_run_id}",
    response_model=CrossLinkResponse,
    summary="Cross-link workflow and sessions",
    description=(
        "Return a workflow run together with all agent sessions whose time window "
        "overlaps the workflow's execution period. "
        "The workflow time window is derived from the `start_time` / `end_time` of its "
        "node states. A session overlaps if its `[started_at, last_updated_at]` interval "
        "intersects `[workflow_start, workflow_end]`. "
        "Heavy blob columns (`events_json`, `messages_json`) are excluded from session records."
    ),
    responses={404: {"description": "Workflow run not found"}},
)
async def cross_link(workflow_run_id: str) -> CrossLinkResponse:
    state_repo = get_state_repo(db_path=DB_PATH)
    try:
        total, states = state_repo.list(workflow_run_id=workflow_run_id, limit=10000)
    finally:
        state_repo.close()

    if total == 0:
        raise HTTPException(
            status_code=404, detail=f"Workflow run {workflow_run_id!r} not found"
        )

    # Determine workflow time window from node states
    start_times = [_parse_dt(s.get("start_time")) for s in states]
    end_times = [_parse_dt(s.get("end_time")) for s in states]

    valid_starts = [t for t in start_times if t is not None]
    valid_ends = [t for t in end_times if t is not None]

    workflow_start: Optional[datetime] = min(valid_starts) if valid_starts else None
    workflow_end: Optional[datetime] = max(valid_ends) if valid_ends else None

    if workflow_end is None and valid_starts:
        workflow_end = max(valid_starts)

    # Find overlapping sessions
    session_repo = get_session_repo(db_path=DB_PATH)
    try:
        _total, all_sessions = session_repo.list(limit=10000)
    finally:
        session_repo.close()

    overlapping: List[Dict[str, Any]] = []
    for session in all_sessions:
        sess_start = _parse_dt(session.get("started_at"))
        sess_end = _parse_dt(session.get("last_updated_at"))
        if _intervals_overlap(workflow_start, workflow_end, sess_start, sess_end):
            overlapping.append(
                {k: v for k, v in session.items() if k not in ("events_json", "messages_json")}
            )

    states.sort(key=lambda s: s.get("start_time") or "")

    return CrossLinkResponse(
        workflow_run_id=workflow_run_id,
        workflow_start=workflow_start.isoformat() if workflow_start else None,
        workflow_end=workflow_end.isoformat() if workflow_end else None,
        node_state_count=total,
        node_states=states,
        overlapping_session_count=len(overlapping),
        overlapping_sessions=overlapping,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _intervals_overlap(
    a_start: Optional[datetime],
    a_end: Optional[datetime],
    b_start: Optional[datetime],
    b_end: Optional[datetime],
) -> bool:
    """Return True if two time intervals overlap (open-ended if bound is None)."""
    if a_start is None and a_end is None:
        return False
    if b_start is None and b_end is None:
        return False

    a_ends_after_b_starts = a_end is None or b_start is None or a_end >= b_start
    b_ends_after_a_starts = b_end is None or a_start is None or b_end >= a_start

    return a_ends_after_b_starts and b_ends_after_a_starts
