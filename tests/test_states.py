"""
test_states.py — Tests for the /states endpoints.
"""

from __future__ import annotations


def _seed_state(repo, state_id: str, workflow_run_id: str = "run-1",
                node_name: str = "node-1", status: str = "success"):
    repo.upsert(state_id, {
        "id": state_id,
        "workflow_run_id": workflow_run_id,
        "node_name": node_name,
        "status": status,
        "start_time": "2024-01-01T10:00:00",
        "end_time": "2024-01-01T10:05:00",
    })
    repo.commit()


class TestListStates:
    def test_empty(self, client):
        resp = client.get("/states")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_list_returns_items(self, client, state_repo):
        _seed_state(state_repo, "st1")
        _seed_state(state_repo, "st2")
        resp = client.get("/states")
        assert resp.status_code == 200
        assert resp.json()["total"] == 2

    def test_filter_by_workflow_run_id(self, client, state_repo):
        _seed_state(state_repo, "st1", workflow_run_id="run-A")
        _seed_state(state_repo, "st2", workflow_run_id="run-B")
        resp = client.get("/states?workflow_run_id=run-A")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["workflow_run_id"] == "run-A"

    def test_filter_by_node_name(self, client, state_repo):
        _seed_state(state_repo, "st1", node_name="alpha")
        _seed_state(state_repo, "st2", node_name="beta")
        resp = client.get("/states?node_name=alpha")
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["node_name"] == "alpha"

    def test_filter_by_status(self, client, state_repo):
        _seed_state(state_repo, "st1", status="success")
        _seed_state(state_repo, "st2", status="error")
        resp = client.get("/states?status=error")
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["status"] == "error"

    def test_pagination(self, client, state_repo):
        for i in range(5):
            _seed_state(state_repo, f"st{i}")
        resp = client.get("/states?limit=2&offset=0")
        assert len(resp.json()["items"]) == 2


class TestGetState:
    def test_get_existing(self, client, state_repo):
        _seed_state(state_repo, "st1")
        resp = client.get("/states/st1")
        assert resp.status_code == 200
        assert resp.json()["id"] == "st1"

    def test_get_not_found(self, client):
        resp = client.get("/states/nonexistent")
        assert resp.status_code == 404
