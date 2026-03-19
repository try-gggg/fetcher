"""
test_workflows.py — Tests for the /workflows endpoints.
"""

from __future__ import annotations


def _seed_state(repo, state_id: str, workflow_run_id: str, node_name: str = "node-1",
                status: str = "success", start_time: str = "2024-01-01T10:00:00",
                end_time: str = "2024-01-01T10:05:00"):
    repo.upsert(state_id, {
        "id": state_id,
        "workflow_run_id": workflow_run_id,
        "node_name": node_name,
        "status": status,
        "start_time": start_time,
        "end_time": end_time,
        "output": {},
    })
    repo.commit()


class TestListWorkflows:
    def test_empty(self, client):
        resp = client.get("/workflows")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_lists_distinct_runs(self, client, state_repo):
        _seed_state(state_repo, "st1", "run-A", node_name="node-1")
        _seed_state(state_repo, "st2", "run-A", node_name="node-2")
        _seed_state(state_repo, "st3", "run-B", node_name="node-1")
        resp = client.get("/workflows")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        run_ids = {item["workflow_run_id"] for item in data["items"]}
        assert "run-A" in run_ids
        assert "run-B" in run_ids

    def test_node_count(self, client, state_repo):
        _seed_state(state_repo, "st1", "run-A", node_name="node-1")
        _seed_state(state_repo, "st2", "run-A", node_name="node-2")
        resp = client.get("/workflows")
        data = resp.json()
        run_a = next(i for i in data["items"] if i["workflow_run_id"] == "run-A")
        assert run_a["node_count"] == 2


class TestGetWorkflow:
    def test_get_existing(self, client, state_repo):
        _seed_state(state_repo, "st1", "run-X")
        resp = client.get("/workflows/run-X")
        assert resp.status_code == 200
        data = resp.json()
        assert data["workflow_run_id"] == "run-X"
        assert data["total"] == 1
        assert len(data["states"]) == 1

    def test_get_not_found(self, client):
        resp = client.get("/workflows/nonexistent")
        assert resp.status_code == 404

    def test_states_ordered_by_start_time(self, client, state_repo):
        _seed_state(state_repo, "st1", "run-X", node_name="node-2",
                    start_time="2024-01-01T10:05:00")
        _seed_state(state_repo, "st2", "run-X", node_name="node-1",
                    start_time="2024-01-01T10:00:00")
        resp = client.get("/workflows/run-X")
        states = resp.json()["states"]
        starts = [s.get("start_time") for s in states]
        assert starts == sorted(starts)


class TestWorkflowTimeline:
    def test_timeline_existing(self, client, state_repo):
        _seed_state(state_repo, "st1", "run-Y", node_name="node-1",
                    start_time="2024-01-01T10:00:00", end_time="2024-01-01T10:05:00")
        resp = client.get("/workflows/run-Y/timeline")
        assert resp.status_code == 200
        data = resp.json()
        assert data["workflow_run_id"] == "run-Y"
        assert len(data["timeline"]) == 1
        entry = data["timeline"][0]
        assert entry["node_name"] == "node-1"
        assert entry["status"] == "success"
        assert entry["duration_ms"] is not None
        assert entry["duration_ms"] == 5 * 60 * 1000  # 5 minutes

    def test_timeline_not_found(self, client):
        resp = client.get("/workflows/nonexistent/timeline")
        assert resp.status_code == 404

    def test_timeline_ordered_by_start(self, client, state_repo):
        _seed_state(state_repo, "st1", "run-Z", node_name="node-2",
                    start_time="2024-01-01T10:10:00", end_time="2024-01-01T10:15:00")
        _seed_state(state_repo, "st2", "run-Z", node_name="node-1",
                    start_time="2024-01-01T10:00:00", end_time="2024-01-01T10:05:00")
        resp = client.get("/workflows/run-Z/timeline")
        timeline = resp.json()["timeline"]
        starts = [t["start_time"] for t in timeline]
        assert starts == sorted(starts)
