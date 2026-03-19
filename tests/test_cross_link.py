"""
test_cross_link.py — Tests for the /cross-link endpoints.
"""

from __future__ import annotations

import json


def _seed_state(repo, state_id: str, workflow_run_id: str,
                start_time: str, end_time: str, node_name: str = "node-1"):
    repo.upsert(state_id, {
        "id": state_id,
        "workflow_run_id": workflow_run_id,
        "node_name": node_name,
        "status": "success",
        "start_time": start_time,
        "end_time": end_time,
    })
    repo.commit()


def _seed_session(repo, session_id: str, started_at: str, last_updated_at: str,
                  agent_id: str = "agent-1"):
    repo.upsert(
        session_id,
        agent_id=agent_id,
        started_at=started_at,
        last_updated_at=last_updated_at,
        origin_provider="anthropic",
        models_used="[]",
        events_json="[]",
        messages_json="[]",
    )
    repo.commit()


class TestCrossLink:
    def test_not_found(self, client):
        resp = client.get("/cross-link/nonexistent")
        assert resp.status_code == 404

    def test_basic_cross_link(self, client, state_repo, session_repo):
        # Workflow runs from 10:00 to 10:10
        _seed_state(state_repo, "st1", "run-A",
                    start_time="2024-01-01T10:00:00",
                    end_time="2024-01-01T10:10:00")

        # Session overlaps (09:55 to 10:05)
        _seed_session(session_repo, "sess1",
                      started_at="2024-01-01T09:55:00",
                      last_updated_at="2024-01-01T10:05:00")

        resp = client.get("/cross-link/run-A")
        assert resp.status_code == 200
        data = resp.json()
        assert data["workflow_run_id"] == "run-A"
        assert data["overlapping_session_count"] == 1
        assert data["overlapping_sessions"][0]["session_id"] == "sess1"

    def test_non_overlapping_session_excluded(self, client, state_repo, session_repo):
        # Workflow runs from 10:00 to 10:10
        _seed_state(state_repo, "st1", "run-B",
                    start_time="2024-01-01T10:00:00",
                    end_time="2024-01-01T10:10:00")

        # Session before the workflow (08:00 to 09:00)
        _seed_session(session_repo, "sess2",
                      started_at="2024-01-01T08:00:00",
                      last_updated_at="2024-01-01T09:00:00")

        resp = client.get("/cross-link/run-B")
        assert resp.status_code == 200
        data = resp.json()
        assert data["overlapping_session_count"] == 0

    def test_response_structure(self, client, state_repo):
        _seed_state(state_repo, "st1", "run-C",
                    start_time="2024-01-01T10:00:00",
                    end_time="2024-01-01T10:10:00")
        resp = client.get("/cross-link/run-C")
        assert resp.status_code == 200
        data = resp.json()
        assert "workflow_run_id" in data
        assert "workflow_start" in data
        assert "workflow_end" in data
        assert "node_states" in data
        assert "overlapping_sessions" in data
        assert data["node_state_count"] == 1

    def test_no_blobs_in_sessions(self, client, state_repo, session_repo):
        _seed_state(state_repo, "st1", "run-D",
                    start_time="2024-01-01T10:00:00",
                    end_time="2024-01-01T10:10:00")
        _seed_session(session_repo, "sess3",
                      started_at="2024-01-01T10:05:00",
                      last_updated_at="2024-01-01T10:08:00")
        resp = client.get("/cross-link/run-D")
        sessions = resp.json()["overlapping_sessions"]
        if sessions:
            for s in sessions:
                assert "events_json" not in s
                assert "messages_json" not in s

    def test_multiple_states_one_workflow(self, client, state_repo, session_repo):
        _seed_state(state_repo, "st1", "run-E", node_name="node-1",
                    start_time="2024-01-01T10:00:00",
                    end_time="2024-01-01T10:05:00")
        _seed_state(state_repo, "st2", "run-E", node_name="node-2",
                    start_time="2024-01-01T10:05:00",
                    end_time="2024-01-01T10:15:00")
        resp = client.get("/cross-link/run-E")
        data = resp.json()
        assert data["node_state_count"] == 2
        assert data["workflow_start"] is not None
        assert data["workflow_end"] is not None
