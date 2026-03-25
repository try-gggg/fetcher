"""
test_endpoints_live.py — Comprehensive endpoint correctness verification.

Seeds a shared in-memory DB with realistic fixture data and calls EVERY
endpoint, asserting both status codes and response body structure/types.

Fixture data
------------
- 2 workflow runs  (run-alpha: 3 nodes, run-beta: 2 nodes)
- 5 sessions       (varied providers, agents, timestamps)
- 5 node states    (as above)
- 2 skills         (different labels)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

WORKFLOW_RUN_A = "run-alpha-2024"
WORKFLOW_RUN_B = "run-beta-2024"

SESSIONS = [
    dict(
        session_id="sess-001",
        agent_id="main",
        started_at="2024-01-01T09:00:00",
        last_updated_at="2024-01-01T09:30:00",
        origin_provider="anthropic",
        origin_surface="discord",
        chat_type="direct",
        is_deleted=0,
        total_tokens_input=1000,
        total_tokens_output=500,
        total_tokens_cache_read=200,
        total_tokens_cache_write=50,
        total_cost=0.07,
        message_count=10,
        assistant_message_count=5,
        tool_call_count=3,
        models_used=json.dumps(["claude-3-5-sonnet-20241022"]),
        providers_used=json.dumps(["anthropic"]),
        events_json=json.dumps([{"type": "start"}, {"type": "message"}]),
        messages_json=json.dumps([{"role": "user", "content": "Hello"}, {"role": "assistant", "content": "Hi"}]),
    ),
    dict(
        session_id="sess-002",
        agent_id="main",
        started_at="2024-01-01T10:00:00",
        last_updated_at="2024-01-01T10:15:00",
        origin_provider="anthropic",
        origin_surface="webchat",
        chat_type="direct",
        is_deleted=0,
        total_tokens_input=2000,
        total_tokens_output=800,
        total_cost=0.12,
        message_count=8,
        models_used=json.dumps(["claude-3-5-sonnet-20241022"]),
        providers_used=json.dumps(["anthropic"]),
        events_json=json.dumps([]),
        messages_json=json.dumps([]),
    ),
    dict(
        session_id="sess-003",
        agent_id="sub-agent",
        started_at="2024-01-01T10:02:00",
        last_updated_at="2024-01-01T10:12:00",
        origin_provider="openai",
        origin_surface="api",
        chat_type="direct",
        is_deleted=0,
        total_tokens_input=500,
        total_tokens_output=200,
        total_cost=0.02,
        message_count=4,
        models_used=json.dumps(["gpt-4o"]),
        providers_used=json.dumps(["openai"]),
        events_json=json.dumps([]),
        messages_json=json.dumps([]),
    ),
    dict(
        session_id="sess-004",
        agent_id="main",
        started_at="2024-01-01T08:00:00",
        last_updated_at="2024-01-01T08:45:00",
        origin_provider="anthropic",
        is_deleted=1,  # soft-deleted
        total_tokens_input=300,
        total_cost=0.03,
        message_count=6,
        models_used=json.dumps([]),
        providers_used=json.dumps([]),
        events_json=json.dumps([]),
        messages_json=json.dumps([]),
    ),
    dict(
        session_id="sess-005",
        agent_id="monitor",
        started_at="2024-01-01T11:00:00",
        last_updated_at="2024-01-01T11:20:00",
        origin_provider="anthropic",
        is_deleted=0,
        total_tokens_input=750,
        total_cost=0.05,
        message_count=3,
        models_used=json.dumps(["claude-3-haiku-20240307"]),
        providers_used=json.dumps(["anthropic"]),
        events_json=json.dumps([]),
        messages_json=json.dumps([]),
    ),
]

STATES = [
    # run-alpha: 3 nodes
    dict(id="st-a1", workflow_run_id=WORKFLOW_RUN_A, node_name="fetch-data",
         status="success", start_time="2024-01-01T10:00:00", end_time="2024-01-01T10:05:00"),
    dict(id="st-a2", workflow_run_id=WORKFLOW_RUN_A, node_name="transform",
         status="success", start_time="2024-01-01T10:05:00", end_time="2024-01-01T10:08:00"),
    dict(id="st-a3", workflow_run_id=WORKFLOW_RUN_A, node_name="store",
         status="error", start_time="2024-01-01T10:08:00", end_time="2024-01-01T10:09:00"),
    # run-beta: 2 nodes
    dict(id="st-b1", workflow_run_id=WORKFLOW_RUN_B, node_name="ingest",
         status="success", start_time="2024-01-01T11:00:00", end_time="2024-01-01T11:10:00"),
    dict(id="st-b2", workflow_run_id=WORKFLOW_RUN_B, node_name="validate",
         status="success", start_time="2024-01-01T11:10:00", end_time="2024-01-01T11:15:00"),
]

SKILLS = [
    dict(skill_id="weather-v1", name="weather", version="1.0",
         description="Fetch weather data", labels=json.dumps(["utility", "external-api"]),
         config_json=json.dumps({"timeout_s": 10})),
    dict(skill_id="search-v2", name="search", version="2.0",
         description="Web search skill", labels=json.dumps(["utility", "search"]),
         config_json=json.dumps({"max_results": 5})),
]


@pytest.fixture(scope="module")
def seeded_client(tmp_path_factory):
    """TestClient with a fully seeded in-memory (actually tmp file) DB."""
    tmp_db = tmp_path_factory.mktemp("data") / "live_test.db"

    # Seed data
    from db_crud.sqlite.connection import get_connection
    from db_crud.sqlite.sessions import SQLiteSessionRepo
    from db_crud.sqlite.states import SQLiteStateRepo
    from db_crud.sqlite.skills import SQLiteSkillRepo

    conn = get_connection(tmp_db)
    conn.close()

    sess_repo = SQLiteSessionRepo(db_path=tmp_db)
    for s in SESSIONS:
        sess_repo.upsert(**s)
    sess_repo.commit()
    sess_repo.close()

    state_repo = SQLiteStateRepo(db_path=tmp_db)
    for st in STATES:
        state_repo.upsert(st["id"], st)
    state_repo.commit()
    state_repo.close()

    skill_repo = SQLiteSkillRepo(db_path=tmp_db)
    for sk in SKILLS:
        skill_repo.upsert(
            sk["skill_id"],
            name=sk["name"],
            version=sk["version"],
            description=sk.get("description"),
            labels=sk["labels"],
            config_json=sk["config_json"],
        )
    skill_repo.commit()
    skill_repo.close()

    # Patch DB_PATH in all route modules
    import src.routes.sessions as sessions_mod
    import src.routes.workflows as workflows_mod
    import src.routes.states as states_mod
    import src.routes.skills as skills_mod
    import src.routes.cross_link as cross_link_mod

    for mod in (sessions_mod, workflows_mod, states_mod, skills_mod, cross_link_mod):
        mod.DB_PATH = tmp_db

    from src.app import create_app
    app = create_app()
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def assert_keys(data: dict, *keys: str):
    for k in keys:
        assert k in data, f"Key {k!r} missing from response: {list(data.keys())}"


def assert_type(data: dict, key: str, expected_type):
    v = data.get(key)
    assert isinstance(v, expected_type), (
        f"Key {key!r}: expected {expected_type.__name__}, got {type(v).__name__} ({v!r})"
    )


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


class TestHealthLive:
    def test_health_status_200(self, seeded_client):
        resp = seeded_client.get("/health")
        assert resp.status_code == 200

    def test_health_body(self, seeded_client):
        data = seeded_client.get("/health").json()
        assert_keys(data, "status")
        assert data["status"] == "ok"


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------


class TestSessionsListLive:
    def test_status_200(self, seeded_client):
        resp = seeded_client.get("/sessions")
        assert resp.status_code == 200

    def test_response_structure(self, seeded_client):
        data = seeded_client.get("/sessions").json()
        assert_keys(data, "total", "offset", "limit", "items")
        assert_type(data, "total", int)
        assert_type(data, "items", list)

    def test_returns_all_sessions(self, seeded_client):
        data = seeded_client.get("/sessions").json()
        assert data["total"] == 5
        ids = {i["session_id"] for i in data["items"]}
        assert "sess-004" in ids  # soft-deleted row included in unfiltered default

    def test_item_structure(self, seeded_client):
        items = seeded_client.get("/sessions").json()["items"]
        assert len(items) > 0
        item = items[0]
        assert_keys(item, "session_id", "agent_id", "origin_provider", "total_cost")
        # No blobs in list
        assert "events_json" not in item
        assert "messages_json" not in item

    def test_filter_agent_id(self, seeded_client):
        data = seeded_client.get("/sessions?agent_id=main").json()
        assert data["total"] == 3  # sess-001, sess-002, sess-004
        for item in data["items"]:
            assert item["agent_id"] == "main"

    def test_filter_origin_provider(self, seeded_client):
        data = seeded_client.get("/sessions?origin_provider=openai").json()
        assert data["total"] == 1
        assert data["items"][0]["session_id"] == "sess-003"

    def test_filter_is_deleted_0(self, seeded_client):
        data = seeded_client.get("/sessions?is_deleted=0").json()
        assert data["total"] == 4
        ids = {i["session_id"] for i in data["items"]}
        assert "sess-004" not in ids

    def test_filter_is_deleted_1(self, seeded_client):
        data = seeded_client.get("/sessions?is_deleted=1").json()
        assert data["total"] == 1
        assert data["items"][0]["session_id"] == "sess-004"

    def test_pagination_limit(self, seeded_client):
        data = seeded_client.get("/sessions?limit=2&offset=0").json()
        assert len(data["items"]) == 2
        assert data["limit"] == 2
        assert data["offset"] == 0

    def test_pagination_offset(self, seeded_client):
        all_ids = {i["session_id"] for i in seeded_client.get("/sessions").json()["items"]}
        page1 = {i["session_id"] for i in seeded_client.get("/sessions?limit=3&offset=0").json()["items"]}
        page2 = {i["session_id"] for i in seeded_client.get("/sessions?limit=3&offset=3").json()["items"]}
        assert page1 | page2 == all_ids
        assert len(page1 & page2) == 0  # no overlap

    def test_empty_filter_returns_200(self, seeded_client):
        resp = seeded_client.get("/sessions?agent_id=nonexistent-agent")
        assert resp.status_code == 200
        assert resp.json()["total"] == 0
        assert resp.json()["items"] == []


class TestSessionDetailLive:
    def test_get_existing(self, seeded_client):
        resp = seeded_client.get("/sessions/sess-001")
        assert resp.status_code == 200

    def test_detail_structure(self, seeded_client):
        data = seeded_client.get("/sessions/sess-001").json()
        assert_keys(data, "session_id", "agent_id", "events_json", "messages_json",
                    "models_used", "providers_used", "total_cost")
        assert data["session_id"] == "sess-001"

    def test_blobs_parsed_as_lists(self, seeded_client):
        data = seeded_client.get("/sessions/sess-001").json()
        assert isinstance(data["events_json"], list)
        assert isinstance(data["messages_json"], list)
        assert isinstance(data["models_used"], list)

    def test_blob_content(self, seeded_client):
        data = seeded_client.get("/sessions/sess-001").json()
        assert len(data["events_json"]) == 2
        assert data["events_json"][0]["type"] == "start"

    def test_not_found_returns_404(self, seeded_client):
        resp = seeded_client.get("/sessions/nonexistent-id")
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()


class TestSessionsTimelineLive:
    def test_status_200(self, seeded_client):
        assert seeded_client.get("/sessions/timeline").status_code == 200

    def test_structure(self, seeded_client):
        data = seeded_client.get("/sessions/timeline").json()
        assert_keys(data, "total", "offset", "limit", "items")

    def test_ordered_by_started_at(self, seeded_client):
        items = seeded_client.get("/sessions/timeline").json()["items"]
        starts = [i["started_at"] for i in items if i.get("started_at")]
        assert starts == sorted(starts)

    def test_item_has_cost_fields(self, seeded_client):
        items = seeded_client.get("/sessions/timeline").json()["items"]
        assert len(items) > 0
        item = items[0]
        assert_keys(item, "session_id", "started_at", "total_cost", "total_tokens_input")

    def test_no_blobs_in_timeline(self, seeded_client):
        items = seeded_client.get("/sessions/timeline").json()["items"]
        for item in items:
            assert "events_json" not in item
            assert "messages_json" not in item

    def test_pagination(self, seeded_client):
        data = seeded_client.get("/sessions/timeline?limit=2").json()
        assert len(data["items"]) == 2


# ---------------------------------------------------------------------------
# Workflows
# ---------------------------------------------------------------------------


class TestWorkflowsListLive:
    def test_status_200(self, seeded_client):
        assert seeded_client.get("/workflows").status_code == 200

    def test_structure(self, seeded_client):
        data = seeded_client.get("/workflows").json()
        assert_keys(data, "total", "items")
        assert_type(data, "items", list)

    def test_returns_two_runs(self, seeded_client):
        data = seeded_client.get("/workflows").json()
        assert data["total"] == 2

    def test_item_structure(self, seeded_client):
        items = seeded_client.get("/workflows").json()["items"]
        item = items[0]
        assert_keys(item, "workflow_run_id", "node_count", "latest_timestamp")
        assert_type(item, "node_count", int)

    def test_node_counts(self, seeded_client):
        items = seeded_client.get("/workflows").json()["items"]
        by_id = {i["workflow_run_id"]: i for i in items}
        assert by_id[WORKFLOW_RUN_A]["node_count"] == 3
        assert by_id[WORKFLOW_RUN_B]["node_count"] == 2

    def test_empty_db_returns_200(self, tmp_path, monkeypatch):
        """Empty DB still returns 200 with zero results."""
        from db_crud.sqlite.connection import get_connection
        empty_db = tmp_path / "empty.db"
        conn = get_connection(empty_db)
        conn.close()

        import src.routes.workflows as workflows_mod
        orig = workflows_mod.DB_PATH
        workflows_mod.DB_PATH = empty_db
        try:
            from src.app import create_app
            app = create_app()
            with TestClient(app) as c:
                resp = c.get("/workflows")
            assert resp.status_code == 200
            assert resp.json()["total"] == 0
        finally:
            workflows_mod.DB_PATH = orig


class TestWorkflowDetailLive:
    def test_get_run_alpha(self, seeded_client):
        resp = seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}")
        assert resp.status_code == 200

    def test_structure(self, seeded_client):
        data = seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}").json()
        assert_keys(data, "workflow_run_id", "total", "states")
        assert data["workflow_run_id"] == WORKFLOW_RUN_A
        assert_type(data, "states", list)

    def test_correct_node_count(self, seeded_client):
        data = seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}").json()
        assert data["total"] == 3

    def test_states_ordered_by_start_time(self, seeded_client):
        states = seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}").json()["states"]
        starts = [s.get("start_time") for s in states]
        assert starts == sorted(starts)

    def test_state_fields(self, seeded_client):
        states = seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}").json()["states"]
        for s in states:
            assert_keys(s, "workflow_run_id", "node_name", "status", "start_time")
            assert s["workflow_run_id"] == WORKFLOW_RUN_A

    def test_not_found_returns_404(self, seeded_client):
        resp = seeded_client.get("/workflows/nonexistent-run")
        assert resp.status_code == 404


class TestWorkflowTimelineLive:
    def test_status_200(self, seeded_client):
        assert seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}/timeline").status_code == 200

    def test_structure(self, seeded_client):
        data = seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}/timeline").json()
        assert_keys(data, "workflow_run_id", "total", "timeline")
        assert_type(data, "timeline", list)

    def test_timeline_entry_fields(self, seeded_client):
        timeline = seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}/timeline").json()["timeline"]
        for entry in timeline:
            assert_keys(entry, "state_id", "node_name", "status", "start_time", "end_time", "duration_ms")

    def test_duration_ms_calculated(self, seeded_client):
        timeline = seeded_client.get(f"/workflows/{WORKFLOW_RUN_A}/timeline").json()["timeline"]
        fetch_data = next(e for e in timeline if e["node_name"] == "fetch-data")
        # 5 minutes = 300,000 ms
        assert fetch_data["duration_ms"] == pytest.approx(300_000)

    def test_ordered_by_start_time(self, seeded_client):
        timeline = seeded_client.get(f"/workflows/{WORKFLOW_RUN_B}/timeline").json()["timeline"]
        starts = [e["start_time"] for e in timeline]
        assert starts == sorted(starts)

    def test_not_found_returns_404(self, seeded_client):
        resp = seeded_client.get("/workflows/nonexistent/timeline")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# States
# ---------------------------------------------------------------------------


class TestStatesListLive:
    def test_status_200(self, seeded_client):
        assert seeded_client.get("/states").status_code == 200

    def test_structure(self, seeded_client):
        data = seeded_client.get("/states").json()
        assert_keys(data, "total", "offset", "limit", "items")

    def test_returns_all_states(self, seeded_client):
        data = seeded_client.get("/states").json()
        assert data["total"] == 5

    def test_filter_workflow_run_id(self, seeded_client):
        data = seeded_client.get(f"/states?workflow_run_id={WORKFLOW_RUN_A}").json()
        assert data["total"] == 3
        for item in data["items"]:
            assert item["workflow_run_id"] == WORKFLOW_RUN_A

    def test_filter_node_name(self, seeded_client):
        data = seeded_client.get("/states?node_name=ingest").json()
        assert data["total"] == 1
        assert data["items"][0]["node_name"] == "ingest"

    def test_filter_status_error(self, seeded_client):
        data = seeded_client.get("/states?status=error").json()
        assert data["total"] == 1
        assert data["items"][0]["node_name"] == "store"

    def test_filter_status_success(self, seeded_client):
        data = seeded_client.get("/states?status=success").json()
        assert data["total"] == 4

    def test_empty_filter_200(self, seeded_client):
        resp = seeded_client.get("/states?node_name=nonexistent")
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    def test_pagination(self, seeded_client):
        data = seeded_client.get("/states?limit=2&offset=0").json()
        assert len(data["items"]) == 2


class TestStateDetailLive:
    def test_get_existing(self, seeded_client):
        resp = seeded_client.get("/states/st-a1")
        assert resp.status_code == 200

    def test_fields(self, seeded_client):
        data = seeded_client.get("/states/st-a1").json()
        assert_keys(data, "id", "workflow_run_id", "node_name", "status", "start_time")
        assert data["id"] == "st-a1"
        assert data["workflow_run_id"] == WORKFLOW_RUN_A

    def test_not_found_returns_404(self, seeded_client):
        resp = seeded_client.get("/states/nonexistent-state")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------


class TestSkillsListLive:
    def test_status_200(self, seeded_client):
        assert seeded_client.get("/skills").status_code == 200

    def test_structure(self, seeded_client):
        data = seeded_client.get("/skills").json()
        assert_keys(data, "total", "offset", "limit", "items")

    def test_returns_all_skills(self, seeded_client):
        data = seeded_client.get("/skills").json()
        assert data["total"] == 2

    def test_item_structure(self, seeded_client):
        items = seeded_client.get("/skills").json()["items"]
        item = items[0]
        assert_keys(item, "skill_id", "name", "version", "labels", "config_json")
        assert isinstance(item["labels"], list)
        assert isinstance(item["config_json"], dict)

    def test_filter_by_label_utility(self, seeded_client):
        data = seeded_client.get("/skills?labels=utility").json()
        assert data["total"] == 2  # both skills have "utility"

    def test_filter_by_label_search(self, seeded_client):
        data = seeded_client.get("/skills?labels=search").json()
        assert data["total"] == 1
        assert data["items"][0]["skill_id"] == "search-v2"

    def test_filter_by_label_external_api(self, seeded_client):
        data = seeded_client.get("/skills?labels=external-api").json()
        assert data["total"] == 1
        assert data["items"][0]["skill_id"] == "weather-v1"

    def test_filter_multi_label(self, seeded_client):
        # "external-api" matches weather, "search" matches search — both included
        data = seeded_client.get("/skills?labels=external-api,search").json()
        assert data["total"] == 2

    def test_filter_no_match_200(self, seeded_client):
        resp = seeded_client.get("/skills?labels=nonexistent")
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    def test_pagination(self, seeded_client):
        data = seeded_client.get("/skills?limit=1").json()
        assert len(data["items"]) == 1

    def test_config_json_is_dict(self, seeded_client):
        items = seeded_client.get("/skills").json()["items"]
        for item in items:
            assert isinstance(item["config_json"], dict)


class TestSkillDetailLive:
    def test_get_existing(self, seeded_client):
        resp = seeded_client.get("/skills/weather-v1")
        assert resp.status_code == 200

    def test_fields(self, seeded_client):
        data = seeded_client.get("/skills/weather-v1").json()
        assert_keys(data, "skill_id", "name", "version", "description", "labels", "config_json")
        assert data["skill_id"] == "weather-v1"
        assert data["name"] == "weather"
        assert isinstance(data["labels"], list)
        assert "utility" in data["labels"]

    def test_config_parsed(self, seeded_client):
        data = seeded_client.get("/skills/weather-v1").json()
        assert isinstance(data["config_json"], dict)
        assert data["config_json"]["timeout_s"] == 10

    def test_not_found_returns_404(self, seeded_client):
        resp = seeded_client.get("/skills/nonexistent-skill")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Cross-link
# ---------------------------------------------------------------------------


class TestCrossLinkLive:
    def test_status_200(self, seeded_client):
        # run-alpha: 10:00–10:09; sessions 002 (10:00–10:15) and 003 (10:02–10:12) overlap
        resp = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_A}")
        assert resp.status_code == 200

    def test_structure(self, seeded_client):
        data = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_A}").json()
        assert_keys(
            data,
            "workflow_run_id",
            "workflow_start",
            "workflow_end",
            "node_state_count",
            "node_states",
            "overlapping_session_count",
            "overlapping_sessions",
        )

    def test_workflow_run_id_correct(self, seeded_client):
        data = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_A}").json()
        assert data["workflow_run_id"] == WORKFLOW_RUN_A

    def test_node_state_count(self, seeded_client):
        data = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_A}").json()
        assert data["node_state_count"] == 3
        assert len(data["node_states"]) == 3

    def test_workflow_time_bounds(self, seeded_client):
        data = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_A}").json()
        assert data["workflow_start"] is not None
        assert data["workflow_end"] is not None
        # Alpha run: 10:00:00 to 10:09:00
        assert "10:00:00" in data["workflow_start"]
        assert "10:09:00" in data["workflow_end"]

    def test_overlapping_sessions_detected(self, seeded_client):
        data = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_A}").json()
        # sess-002 (10:00–10:15) and sess-003 (10:02–10:12) overlap with run-alpha (10:00–10:09)
        assert data["overlapping_session_count"] >= 2
        overlap_ids = {s["session_id"] for s in data["overlapping_sessions"]}
        assert "sess-002" in overlap_ids
        assert "sess-003" in overlap_ids

    def test_no_blobs_in_overlapping_sessions(self, seeded_client):
        data = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_A}").json()
        for sess in data["overlapping_sessions"]:
            assert "events_json" not in sess
            assert "messages_json" not in sess

    def test_node_states_ordered_by_start(self, seeded_client):
        states = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_A}").json()["node_states"]
        starts = [s.get("start_time") for s in states]
        assert starts == sorted(starts)

    def test_not_found_returns_404(self, seeded_client):
        resp = seeded_client.get("/cross-link/nonexistent-workflow")
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()

    def test_non_overlapping_session_excluded(self, seeded_client):
        # run-beta runs 11:00–11:15; sess-001 (09:00–09:30) should NOT overlap
        data = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_B}").json()
        overlap_ids = {s["session_id"] for s in data["overlapping_sessions"]}
        assert "sess-001" not in overlap_ids

    def test_run_beta_overlap(self, seeded_client):
        # run-beta: 11:00–11:15; sess-005 (11:00–11:20) should overlap
        data = seeded_client.get(f"/cross-link/{WORKFLOW_RUN_B}").json()
        overlap_ids = {s["session_id"] for s in data["overlapping_sessions"]}
        assert "sess-005" in overlap_ids
