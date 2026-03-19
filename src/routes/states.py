"""
states.py — Node state routes for the fetcher API.

Endpoints
---------
GET /states             — list node_states with filters
GET /states/{state_id}  — single node state
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query

from db_crud import get_state_repo
from ..config import DB_PATH
from ..models import StateListResponse

router = APIRouter()


def _get_repo():
    return get_state_repo(db_path=DB_PATH)


# ---------------------------------------------------------------------------
# GET /states
# ---------------------------------------------------------------------------


@router.get(
    "",
    response_model=StateListResponse,
    summary="List node states",
    description=(
        "Return a paginated list of node states. Supports filtering by "
        "`workflow_run_id`, `node_name`, and `status` to narrow results."
    ),
)
async def list_states(
    workflow_run_id: Optional[str] = Query(
        None, description="Filter to a specific workflow run"
    ),
    node_name: Optional[str] = Query(
        None, description="Filter by node name (exact match)"
    ),
    status: Optional[str] = Query(
        None, description="Filter by execution status (e.g. 'success', 'error', 'running')"
    ),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    offset: int = Query(0, ge=0, description="Number of records to skip (pagination)"),
) -> StateListResponse:
    repo = _get_repo()
    try:
        total, items = repo.list(
            workflow_run_id=workflow_run_id,
            node_name=node_name,
            status=status,
            limit=limit,
            offset=offset,
        )
    finally:
        repo.close()

    return StateListResponse(total=total, offset=offset, limit=limit, items=items)


# ---------------------------------------------------------------------------
# GET /states/{state_id}
# ---------------------------------------------------------------------------


@router.get(
    "/{state_id}",
    response_model=Dict[str, Any],
    summary="Get node state",
    description="Fetch a single node state document by its primary key.",
    responses={404: {"description": "Node state not found"}},
)
async def get_state(state_id: str) -> Dict[str, Any]:
    repo = _get_repo()
    try:
        state = repo.get(state_id)
    finally:
        repo.close()

    if state is None:
        raise HTTPException(status_code=404, detail=f"State {state_id!r} not found")

    return state
