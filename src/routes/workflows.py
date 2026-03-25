"""
workflows.py — Workflow routes for the fetcher API.

Endpoints
---------
GET /workflows                              — list distinct workflow runs
GET /workflows/{workflow_run_id}            — all node states for a run
GET /workflows/{workflow_run_id}/timeline   — node states as a timeline view
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException

from db_crud import get_state_repo
from ..config import DB_PATH
from ..models import (
    TimelineEntry,
    WorkflowDetailResponse,
    WorkflowListResponse,
    WorkflowSummary,
    WorkflowTimelineResponse,
)

router = APIRouter()


def _get_repo():
    return get_state_repo(db_path=DB_PATH)


# ---------------------------------------------------------------------------
# GET /workflows
# ---------------------------------------------------------------------------


@router.get(
    "",
    response_model=WorkflowListResponse,
    summary="List workflow runs",
    description=(
        "Return all distinct workflow runs with aggregate statistics: "
        "node count and the timestamp of the most recent node state."
    ),
)
async def list_workflows() -> WorkflowListResponse:
    repo = _get_repo()
    try:
        total, items = repo.list_workflows()
    finally:
        repo.close()

    summaries = [WorkflowSummary(**item) for item in items]
    return WorkflowListResponse(total=total, items=summaries)


# ---------------------------------------------------------------------------
# GET /workflows/{workflow_run_id}/timeline  — BEFORE /{workflow_run_id}
# ---------------------------------------------------------------------------


@router.get(
    "/{workflow_run_id}/timeline",
    response_model=WorkflowTimelineResponse,
    summary="Workflow node timeline",
    description=(
        "Return all node states for a workflow run as a timeline view. "
        "Each entry includes `node_name`, `status`, `start_time`, `end_time`, "
        "and `duration_ms` (wall-clock duration in milliseconds, null if times are missing)."
    ),
    responses={404: {"description": "Workflow run not found"}},
)
async def workflow_timeline(workflow_run_id: str) -> WorkflowTimelineResponse:
    repo = _get_repo()
    try:
        total, states = repo.list(workflow_run_id=workflow_run_id, limit=10000)
    finally:
        repo.close()

    if total == 0:
        raise HTTPException(
            status_code=404, detail=f"Workflow run {workflow_run_id!r} not found"
        )

    states.sort(key=lambda s: s.get("start_time") or "")

    timeline = []
    for state in states:
        start = state.get("start_time")
        end = state.get("end_time")
        duration_ms: Optional[float] = None
        if start and end:
            try:
                from datetime import datetime

                def _parse_dt(s: str):
                    return datetime.fromisoformat(s.replace("Z", "+00:00"))

                duration_ms = (_parse_dt(end) - _parse_dt(start)).total_seconds() * 1000
            except Exception:
                pass

        # Gate fields — sourced from the state document if present.
        # These are populated by state-logger gate events (gate_entered /
        # gate_routed / gate_timeout).  Until state-logger Phase 3 integration
        # is complete they will be None for all nodes.
        # TODO: wire gate event storage so route_taken / node_subtype are
        #       stored in the state document and surfaced here automatically.
        timeline.append(
            TimelineEntry(
                state_id=state.get("id"),
                node_name=state.get("node_name"),
                status=state.get("status"),
                start_time=start,
                end_time=end,
                duration_ms=duration_ms,
                route_taken=state.get("route_taken"),
                node_subtype=state.get("node_subtype"),
            )
        )

    return WorkflowTimelineResponse(
        workflow_run_id=workflow_run_id, total=total, timeline=timeline
    )


# ---------------------------------------------------------------------------
# GET /workflows/{workflow_run_id}
# ---------------------------------------------------------------------------


@router.get(
    "/{workflow_run_id}",
    response_model=WorkflowDetailResponse,
    summary="Get workflow run",
    description=(
        "Return all node states for the given workflow run, "
        "ordered by `start_time` ascending."
    ),
    responses={404: {"description": "Workflow run not found"}},
)
async def get_workflow(workflow_run_id: str) -> WorkflowDetailResponse:
    repo = _get_repo()
    try:
        total, states = repo.list(workflow_run_id=workflow_run_id, limit=10000)
    finally:
        repo.close()

    if total == 0:
        raise HTTPException(
            status_code=404, detail=f"Workflow run {workflow_run_id!r} not found"
        )

    states.sort(key=lambda s: s.get("start_time") or "")
    return WorkflowDetailResponse(
        workflow_run_id=workflow_run_id, total=total, states=states
    )
