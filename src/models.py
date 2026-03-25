"""
models.py — Pydantic response models for the fetcher API.

These models drive FastAPI's OpenAPI schema generation: field-level
descriptions, types, and examples all appear in the generated spec.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------


class SessionSummary(BaseModel):
    """Session row without heavy JSON blob columns (for list / timeline views)."""

    session_id: str = Field(..., description="Unique session identifier")
    agent_id: Optional[str] = Field(None, description="Agent that owns this session")
    session_key: Optional[str] = Field(None, description="Composite session key string")
    version: Optional[int] = Field(None, description="Session schema version")
    cwd: Optional[str] = Field(None, description="Working directory at session start")
    started_at: Optional[str] = Field(None, description="ISO-8601 timestamp when the session started")
    last_updated_at: Optional[str] = Field(None, description="ISO-8601 timestamp of the last update")
    origin_provider: Optional[str] = Field(None, description="LLM provider (e.g. 'anthropic', 'openai')")
    origin_surface: Optional[str] = Field(None, description="Channel surface (e.g. 'discord', 'webchat')")
    chat_type: Optional[str] = Field(None, description="Chat modality (e.g. 'direct', 'group')")
    is_deleted: Optional[int] = Field(None, description="Soft-delete flag: 1 = deleted, 0 = active")
    is_reset: Optional[int] = Field(None, description="Reset flag: 1 = session was reset")
    reset_at: Optional[str] = Field(None, description="ISO-8601 timestamp of last reset")
    file_path: Optional[str] = Field(None, description="Source file path for file-ingested sessions")
    total_tokens_input: Optional[int] = Field(None, description="Cumulative input token count")
    total_tokens_output: Optional[int] = Field(None, description="Cumulative output token count")
    total_tokens_cache_read: Optional[int] = Field(None, description="Cumulative cache-read token count")
    total_tokens_cache_write: Optional[int] = Field(None, description="Cumulative cache-write token count")
    total_cost: Optional[float] = Field(None, description="Estimated total cost in USD")
    message_count: Optional[int] = Field(None, description="Total message count")
    assistant_message_count: Optional[int] = Field(None, description="Assistant-turn message count")
    tool_call_count: Optional[int] = Field(None, description="Total tool-call count")
    models_used: Optional[Any] = Field(None, description="List of distinct model names used")
    providers_used: Optional[Any] = Field(None, description="List of distinct provider names used")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "session_id": "sess-abc123",
                    "agent_id": "main",
                    "started_at": "2024-01-01T10:00:00",
                    "last_updated_at": "2024-01-01T10:30:00",
                    "origin_provider": "anthropic",
                    "total_tokens_input": 1500,
                    "total_tokens_output": 800,
                    "total_cost": 0.05,
                    "message_count": 12,
                    "models_used": ["claude-3-5-sonnet-20241022"],
                }
            ]
        }
    }


class SessionDetail(SessionSummary):
    """Full session row including parsed JSON blob columns."""

    events_json: Optional[Any] = Field(None, description="List of all session events (parsed JSON)")
    messages_json: Optional[Any] = Field(None, description="List of all messages (parsed JSON)")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "session_id": "sess-abc123",
                    "agent_id": "main",
                    "started_at": "2024-01-01T10:00:00",
                    "last_updated_at": "2024-01-01T10:30:00",
                    "origin_provider": "anthropic",
                    "total_tokens_input": 1500,
                    "total_tokens_output": 800,
                    "total_cost": 0.05,
                    "message_count": 12,
                    "models_used": ["claude-3-5-sonnet-20241022"],
                    "events_json": [{"type": "message", "role": "user"}],
                    "messages_json": [{"role": "user", "content": "Hello"}],
                }
            ]
        }
    }


class SessionListResponse(BaseModel):
    """Paginated list of sessions."""

    total: int = Field(..., description="Total number of sessions matching the filter")
    offset: int = Field(..., description="Current pagination offset")
    limit: int = Field(..., description="Current pagination limit")
    items: List[SessionSummary] = Field(..., description="Session records for this page")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "total": 42,
                    "offset": 0,
                    "limit": 100,
                    "items": [
                        {
                            "session_id": "sess-abc123",
                            "agent_id": "main",
                            "started_at": "2024-01-01T10:00:00",
                            "origin_provider": "anthropic",
                            "total_cost": 0.05,
                        }
                    ],
                }
            ]
        }
    }


class TimelineSessionItem(BaseModel):
    """Lightweight session record for timeline views."""

    session_id: str = Field(..., description="Unique session identifier")
    agent_id: Optional[str] = Field(None, description="Agent that owns this session")
    started_at: Optional[str] = Field(None, description="ISO-8601 start timestamp")
    last_updated_at: Optional[str] = Field(None, description="ISO-8601 last-updated timestamp")
    origin_provider: Optional[str] = Field(None, description="LLM provider")
    total_tokens_input: Optional[int] = Field(None, description="Cumulative input tokens")
    total_tokens_output: Optional[int] = Field(None, description="Cumulative output tokens")
    total_tokens_cache_read: Optional[int] = Field(None, description="Cache-read tokens")
    total_tokens_cache_write: Optional[int] = Field(None, description="Cache-write tokens")
    total_cost: Optional[float] = Field(None, description="Estimated total cost in USD")
    message_count: Optional[int] = Field(None, description="Total message count")
    models_used: Optional[Any] = Field(None, description="List of model names used")


class SessionTimelineResponse(BaseModel):
    """Sessions ordered by started_at with token/cost summary."""

    total: int = Field(..., description="Total number of sessions")
    offset: int = Field(..., description="Current pagination offset")
    limit: int = Field(..., description="Current pagination limit")
    items: List[TimelineSessionItem] = Field(
        ..., description="Session summaries sorted by started_at ascending"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "total": 3,
                    "offset": 0,
                    "limit": 100,
                    "items": [
                        {
                            "session_id": "sess-001",
                            "started_at": "2024-01-01T09:00:00",
                            "total_cost": 0.02,
                            "total_tokens_input": 400,
                        }
                    ],
                }
            ]
        }
    }


# ---------------------------------------------------------------------------
# Workflows
# ---------------------------------------------------------------------------


class WorkflowSummary(BaseModel):
    """Distinct workflow run with aggregate statistics."""

    workflow_run_id: str = Field(..., description="Unique workflow run identifier")
    node_count: int = Field(..., description="Number of node states in this run")
    latest_timestamp: Optional[str] = Field(
        None, description="ISO-8601 timestamp of the most recent node state"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "workflow_run_id": "wf-run-2024-001",
                    "node_count": 5,
                    "latest_timestamp": "2024-01-01T10:15:00",
                }
            ]
        }
    }


class WorkflowListResponse(BaseModel):
    """List of distinct workflow runs."""

    total: int = Field(..., description="Total number of distinct workflow runs")
    items: List[WorkflowSummary] = Field(..., description="Workflow run records")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "total": 2,
                    "items": [
                        {
                            "workflow_run_id": "wf-run-2024-001",
                            "node_count": 3,
                            "latest_timestamp": "2024-01-01T10:15:00",
                        }
                    ],
                }
            ]
        }
    }


class WorkflowDetailResponse(BaseModel):
    """All node states for a workflow run."""

    workflow_run_id: str = Field(..., description="Workflow run identifier")
    total: int = Field(..., description="Total number of node states in this run")
    states: List[Dict[str, Any]] = Field(
        ..., description="Node state documents ordered by start_time ascending"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "workflow_run_id": "wf-run-2024-001",
                    "total": 2,
                    "states": [
                        {
                            "id": "st-001",
                            "workflow_run_id": "wf-run-2024-001",
                            "node_name": "fetch-data",
                            "status": "success",
                            "start_time": "2024-01-01T10:00:00",
                            "end_time": "2024-01-01T10:05:00",
                        }
                    ],
                }
            ]
        }
    }


class TimelineEntry(BaseModel):
    """Single node in a workflow timeline view."""

    state_id: Optional[str] = Field(None, description="Node state identifier")
    node_name: Optional[str] = Field(None, description="Name of the workflow node")
    status: Optional[str] = Field(None, description="Execution status (success, error, running, …)")
    start_time: Optional[str] = Field(None, description="ISO-8601 node start timestamp")
    end_time: Optional[str] = Field(None, description="ISO-8601 node end timestamp")
    duration_ms: Optional[float] = Field(
        None, description="Wall-clock duration in milliseconds (null if times unavailable)"
    )
    # Gate node fields — populated once state-logger gate events (gate_entered,
    # gate_routed, gate_timeout) are wired into the fetcher storage layer.
    # TODO: read route_taken and node_subtype from gate-event records once
    #       state-logger Phase 3 integration is complete.
    route_taken: Optional[str] = Field(
        None,
        description=(
            "Route key chosen by a gate node (e.g. 'yes', 'no', 'timeout'). "
            "None for non-gate nodes or when gate events are not yet stored."
        ),
    )
    node_subtype: Optional[str] = Field(
        None,
        description=(
            "Gate node sub-type: 'condition', 'human', or None for non-gate nodes."
        ),
    )


class WorkflowTimelineResponse(BaseModel):
    """Node states for a workflow run presented as a timeline."""

    workflow_run_id: str = Field(..., description="Workflow run identifier")
    total: int = Field(..., description="Number of nodes in the timeline")
    timeline: List[TimelineEntry] = Field(
        ..., description="Timeline entries ordered by start_time ascending"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "workflow_run_id": "wf-run-2024-001",
                    "total": 2,
                    "timeline": [
                        {
                            "state_id": "st-001",
                            "node_name": "fetch-data",
                            "status": "success",
                            "start_time": "2024-01-01T10:00:00",
                            "end_time": "2024-01-01T10:05:00",
                            "duration_ms": 300000,
                            "route_taken": None,
                            "node_subtype": None,
                        }
                    ],
                }
            ]
        }
    }


# ---------------------------------------------------------------------------
# States
# ---------------------------------------------------------------------------


class StateListResponse(BaseModel):
    """Paginated list of node states."""

    total: int = Field(..., description="Total matching node states")
    offset: int = Field(..., description="Current pagination offset")
    limit: int = Field(..., description="Current pagination limit")
    items: List[Dict[str, Any]] = Field(..., description="Node state documents")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "total": 10,
                    "offset": 0,
                    "limit": 100,
                    "items": [
                        {
                            "id": "st-001",
                            "workflow_run_id": "wf-run-2024-001",
                            "node_name": "fetch-data",
                            "status": "success",
                            "start_time": "2024-01-01T10:00:00",
                            "end_time": "2024-01-01T10:05:00",
                        }
                    ],
                }
            ]
        }
    }


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------


class SkillRecord(BaseModel):
    """Registered skill metadata."""

    skill_id: str = Field(..., description="Unique skill identifier")
    name: str = Field(..., description="Human-readable skill name")
    version: str = Field(..., description="Skill version string (e.g. '1.0.0')")
    description: Optional[str] = Field(None, description="Short description of the skill")
    labels: Optional[Any] = Field(None, description="List of routing label strings")
    config_json: Optional[Any] = Field(None, description="Arbitrary JSON configuration blob")
    created_at: Optional[str] = Field(None, description="ISO-8601 creation timestamp")
    updated_at: Optional[str] = Field(None, description="ISO-8601 last-update timestamp")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "skill_id": "weather-v1",
                    "name": "weather",
                    "version": "1.0",
                    "description": "Fetch weather data for a location",
                    "labels": ["utility", "external-api"],
                    "config_json": {"timeout_s": 10},
                    "created_at": "2024-01-01T00:00:00",
                    "updated_at": "2024-01-15T12:00:00",
                }
            ]
        }
    }


class SkillListResponse(BaseModel):
    """Paginated list of registered skills."""

    total: int = Field(..., description="Total matching skills")
    offset: int = Field(..., description="Current pagination offset")
    limit: int = Field(..., description="Current pagination limit")
    items: List[SkillRecord] = Field(..., description="Skill records")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "total": 5,
                    "offset": 0,
                    "limit": 100,
                    "items": [
                        {
                            "skill_id": "weather-v1",
                            "name": "weather",
                            "version": "1.0",
                            "labels": ["utility"],
                            "config_json": {},
                        }
                    ],
                }
            ]
        }
    }


# ---------------------------------------------------------------------------
# Cross-link
# ---------------------------------------------------------------------------


class CrossLinkResponse(BaseModel):
    """Cross-link of a workflow run with overlapping agent sessions."""

    workflow_run_id: str = Field(..., description="Workflow run identifier")
    workflow_start: Optional[str] = Field(
        None, description="ISO-8601 earliest start_time across all node states"
    )
    workflow_end: Optional[str] = Field(
        None, description="ISO-8601 latest end_time across all node states"
    )
    node_state_count: int = Field(..., description="Total number of node states in this run")
    node_states: List[Dict[str, Any]] = Field(
        ..., description="All node state documents, ordered by start_time"
    )
    overlapping_session_count: int = Field(
        ..., description="Number of sessions whose time window overlaps the workflow"
    )
    overlapping_sessions: List[Dict[str, Any]] = Field(
        ...,
        description=(
            "Sessions whose [started_at, last_updated_at] window overlaps "
            "[workflow_start, workflow_end]. Heavy blob columns (events_json, "
            "messages_json) are excluded."
        ),
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "workflow_run_id": "wf-run-2024-001",
                    "workflow_start": "2024-01-01T10:00:00+00:00",
                    "workflow_end": "2024-01-01T10:15:00+00:00",
                    "node_state_count": 3,
                    "node_states": [
                        {
                            "id": "st-001",
                            "node_name": "fetch-data",
                            "status": "success",
                            "start_time": "2024-01-01T10:00:00",
                        }
                    ],
                    "overlapping_session_count": 1,
                    "overlapping_sessions": [
                        {
                            "session_id": "sess-abc123",
                            "agent_id": "main",
                            "started_at": "2024-01-01T09:55:00",
                            "last_updated_at": "2024-01-01T10:10:00",
                        }
                    ],
                }
            ]
        }
    }


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    """Liveness check response."""

    status: str = Field(..., description="Always 'ok' when the service is running")

    model_config = {
        "json_schema_extra": {"examples": [{"status": "ok"}]}
    }
