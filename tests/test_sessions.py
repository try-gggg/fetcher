"""
test_sessions.py — Tests for the /sessions endpoints.
"""

from __future__ import annotations

import json


def _seed_session(repo, session_id: str, **kwargs):
    defaults = dict(
        agent_id="agent-1",
        started_at="2024-01-01T10:00:00",
        last_updated_at="2024-01-01T11:00:00",
        origin_provider="anthropic",
        total_tokens_input=100,
        total_tokens_output=50,
        total_cost=0.01,
        message_count=5,
        models_used=json.dumps(["claude-3"]),
        events_json=json.dumps([{"type": "start"}]),
        messages_json=json.dumps([{"role": "user", "content": "hi"}]),
    )
    defaults.update(kwargs)
    repo.upsert(session_id, **defaults)
    repo.commit()


class TestHealthCheck:
    def test_health(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestListSessions:
    def test_empty(self, client):
        resp = client.get("/sessions")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_list_returns_sessions(self, client, session_repo):
        _seed_session(session_repo, "s1")
        _seed_session(session_repo, "s2", agent_id="agent-2")
        resp = client.get("/sessions")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2

    def test_filter_by_agent_id(self, client, session_repo):
        _seed_session(session_repo, "s1", agent_id="agent-A")
        _seed_session(session_repo, "s2", agent_id="agent-B")
        resp = client.get("/sessions?agent_id=agent-A")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["session_id"] == "s1"

    def test_filter_by_origin_provider(self, client, session_repo):
        _seed_session(session_repo, "s1", origin_provider="anthropic")
        _seed_session(session_repo, "s2", origin_provider="openai")
        resp = client.get("/sessions?origin_provider=openai")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["session_id"] == "s2"

    def test_filter_by_is_deleted(self, client, session_repo):
        _seed_session(session_repo, "s1", is_deleted=0)
        _seed_session(session_repo, "s2", is_deleted=1)
        resp = client.get("/sessions?is_deleted=0")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["session_id"] == "s1"

    def test_no_blobs_in_list(self, client, session_repo):
        _seed_session(session_repo, "s1")
        resp = client.get("/sessions")
        item = resp.json()["items"][0]
        assert "events_json" not in item
        assert "messages_json" not in item

    def test_pagination(self, client, session_repo):
        for i in range(5):
            _seed_session(session_repo, f"s{i}")
        resp = client.get("/sessions?limit=2&offset=0")
        assert len(resp.json()["items"]) == 2
        resp2 = client.get("/sessions?limit=2&offset=2")
        assert len(resp2.json()["items"]) == 2


class TestGetSession:
    def test_get_existing(self, client, session_repo):
        _seed_session(session_repo, "s1")
        resp = client.get("/sessions/s1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] == "s1"
        # Blobs should be parsed as JSON
        assert isinstance(data["events_json"], list)
        assert isinstance(data["messages_json"], list)

    def test_get_not_found(self, client):
        resp = client.get("/sessions/nonexistent")
        assert resp.status_code == 404

    def test_get_parses_models_used(self, client, session_repo):
        _seed_session(session_repo, "s1", models_used=json.dumps(["claude-3", "gpt-4"]))
        resp = client.get("/sessions/s1")
        assert isinstance(resp.json()["models_used"], list)
        assert "claude-3" in resp.json()["models_used"]


class TestSessionsTimeline:
    def test_timeline_empty(self, client):
        resp = client.get("/sessions/timeline")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_timeline_ordered_by_started_at(self, client, session_repo):
        _seed_session(session_repo, "s1", started_at="2024-01-01T10:00:00")
        _seed_session(session_repo, "s2", started_at="2024-01-01T09:00:00")
        _seed_session(session_repo, "s3", started_at="2024-01-01T11:00:00")
        resp = client.get("/sessions/timeline")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) == 3
        starts = [i["started_at"] for i in items]
        assert starts == sorted(starts)

    def test_timeline_has_cost_summary(self, client, session_repo):
        _seed_session(session_repo, "s1", total_cost=0.05, total_tokens_input=200)
        resp = client.get("/sessions/timeline")
        item = resp.json()["items"][0]
        assert item["total_cost"] == 0.05
        assert item["total_tokens_input"] == 200

    def test_timeline_no_blobs(self, client, session_repo):
        _seed_session(session_repo, "s1")
        resp = client.get("/sessions/timeline")
        item = resp.json()["items"][0]
        assert "events_json" not in item
        assert "messages_json" not in item
