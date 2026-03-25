"""
test_workflow_gate_fields.py — Tests for gate-node fields in the workflow timeline.

Gate nodes produce gate_entered / gate_routed / gate_timeout lifecycle events
(state-logger Phase 3).  The timeline response must expose two optional fields
on every node item:
  - route_taken   — the route key chosen by a gate node (None for non-gate nodes)
  - node_subtype  — "condition", "human", or None for non-gate nodes

Until state-logger gate events are wired into the fetcher storage layer these
fields default to None.  The tests here assert that:

1. The fields are present in the response for gate-node states (even if None).
2. The fields are null for ordinary agent-node states.
"""

from __future__ import annotations


def _seed_state(repo, state_id: str, workflow_run_id: str, **extra) -> None:
    """Insert a minimal node state document into the state repo."""
    doc = {
        "id": state_id,
        "workflow_run_id": workflow_run_id,
        "node_name": extra.pop("node_name", "node-1"),
        "status": extra.pop("status", "success"),
        "start_time": extra.pop("start_time", "2024-01-01T10:00:00"),
        "end_time": extra.pop("end_time", "2024-01-01T10:05:00"),
        "output": {},
    }
    doc.update(extra)  # allow caller to inject route_taken, node_subtype, etc.
    repo.upsert(state_id, doc)
    repo.commit()


class TestWorkflowTimelineGateFields:
    def test_workflow_timeline_gate_fields_present(self, client, state_repo):
        """Gate-node state: route_taken and node_subtype keys must be in response
        (values may be None when state-logger gate events are not yet stored)."""
        _seed_state(
            state_repo,
            "st-gate-1",
            "run-gate-A",
            node_name="gate-node",
            node_subtype="condition",
            route_taken="yes",
        )
        resp = client.get("/workflows/run-gate-A/timeline")
        assert resp.status_code == 200
        timeline = resp.json()["timeline"]
        assert len(timeline) == 1
        entry = timeline[0]
        # Both keys must be present regardless of value
        assert "route_taken" in entry
        assert "node_subtype" in entry
        # Values should reflect what was stored
        assert entry["route_taken"] == "yes"
        assert entry["node_subtype"] == "condition"

    def test_workflow_timeline_non_gate_node_has_null_gate_fields(
        self, client, state_repo
    ):
        """Ordinary agent-node state: route_taken and node_subtype must be null."""
        _seed_state(
            state_repo,
            "st-agent-1",
            "run-agent-B",
            node_name="agent-node",
        )
        resp = client.get("/workflows/run-agent-B/timeline")
        assert resp.status_code == 200
        timeline = resp.json()["timeline"]
        assert len(timeline) == 1
        entry = timeline[0]
        assert "route_taken" in entry
        assert "node_subtype" in entry
        assert entry["route_taken"] is None
        assert entry["node_subtype"] is None
