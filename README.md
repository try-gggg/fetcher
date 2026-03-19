# ClawTower Fetcher API

The **fetcher** is the read-side observability component for ClawTower. It retrieves workflow and session data from storage so monitoring tools, dashboards, or APIs can expose system activity in a useful way. While loggers write execution data, the fetcher serves it back for analysis and visibility.

- **Port:** `5003`
- **Backend:** FastAPI + uvicorn
- **Storage:** Reads from the shared `clawtower.db` SQLite database via `db-crud`

---

## Endpoints

### Health

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness check — returns `{"status": "ok"}` |

---

### Sessions

| Method | Path | Description |
|--------|------|-------------|
| GET | `/sessions` | List sessions |
| GET | `/sessions/{session_id}` | Single session with full events + messages |
| GET | `/sessions/timeline` | Sessions ordered by `started_at` with token/cost summary |

#### GET /sessions

Query params:
- `agent_id` — filter by agent ID
- `origin_provider` — filter by provider (e.g. `anthropic`)
- `is_deleted` — `0` or `1`
- `limit` (default 100, max 1000)
- `offset` (default 0)

Response:
```json
{
  "total": 42,
  "offset": 0,
  "limit": 100,
  "items": [{ "session_id": "...", "agent_id": "...", ... }]
}
```

Note: `events_json` and `messages_json` are excluded from list responses.

#### GET /sessions/{session_id}

Returns the full session row with parsed JSON fields:
- `events_json` — list of events
- `messages_json` — list of messages
- `models_used` — list of model names
- `providers_used` — list of provider names

#### GET /sessions/timeline

Query params: `limit`, `offset`

Response — sessions sorted by `started_at` (ascending):
```json
{
  "total": 10,
  "offset": 0,
  "limit": 100,
  "items": [{
    "session_id": "...",
    "started_at": "2024-01-01T10:00:00",
    "total_tokens_input": 500,
    "total_tokens_output": 200,
    "total_cost": 0.05,
    ...
  }]
}
```

---

### Workflows

| Method | Path | Description |
|--------|------|-------------|
| GET | `/workflows` | List distinct workflow runs |
| GET | `/workflows/{workflow_run_id}` | All node states for a run |
| GET | `/workflows/{workflow_run_id}/timeline` | Node states as a timeline view |

#### GET /workflows

Response:
```json
{
  "total": 5,
  "items": [{
    "workflow_run_id": "run-abc",
    "node_count": 3,
    "latest_timestamp": "2024-01-01T10:15:00"
  }]
}
```

#### GET /workflows/{workflow_run_id}

Returns all node states ordered by `start_time`:
```json
{
  "workflow_run_id": "run-abc",
  "total": 3,
  "states": [{ "id": "...", "node_name": "...", "status": "success", ... }]
}
```

#### GET /workflows/{workflow_run_id}/timeline

Returns a timeline view with duration calculation:
```json
{
  "workflow_run_id": "run-abc",
  "total": 3,
  "timeline": [{
    "state_id": "...",
    "node_name": "fetch-data",
    "status": "success",
    "start_time": "2024-01-01T10:00:00",
    "end_time": "2024-01-01T10:05:00",
    "duration_ms": 300000
  }]
}
```

---

### States

| Method | Path | Description |
|--------|------|-------------|
| GET | `/states` | List node states |
| GET | `/states/{state_id}` | Single node state |

#### GET /states

Query params:
- `workflow_run_id`
- `node_name`
- `status`
- `limit`, `offset`

Response:
```json
{
  "total": 10,
  "offset": 0,
  "limit": 100,
  "items": [{ "id": "...", "workflow_run_id": "...", "node_name": "...", ... }]
}
```

---

### Skills

| Method | Path | Description |
|--------|------|-------------|
| GET | `/skills` | List registered skills |
| GET | `/skills/{skill_id}` | Single skill |

#### GET /skills

Query params:
- `labels` — comma-separated label filter (e.g. `nlp,search`)
- `limit`, `offset`

Response:
```json
{
  "total": 5,
  "offset": 0,
  "limit": 100,
  "items": [{
    "skill_id": "...",
    "name": "weather",
    "version": "1.0",
    "labels": ["utility"],
    "config_json": {}
  }]
}
```

---

### Cross-Link

| Method | Path | Description |
|--------|------|-------------|
| GET | `/cross-link/{workflow_run_id}` | Workflow run + overlapping sessions |

Returns the workflow run's time bounds, all node states, and all sessions whose time window overlaps with the workflow execution period:

```json
{
  "workflow_run_id": "run-abc",
  "workflow_start": "2024-01-01T10:00:00+00:00",
  "workflow_end": "2024-01-01T10:15:00+00:00",
  "node_state_count": 3,
  "node_states": [...],
  "overlapping_session_count": 2,
  "overlapping_sessions": [...]
}
```

---

## Running Locally

```bash
# Install
cd fetcher
pip install -e ".[dev]"

# Run with default settings (port 5003)
python3 -m uvicorn src.app:app --host 0.0.0.0 --port 5003

# Run with custom DB path
DB_PATH=/path/to/clawtower.db PORT=5004 python3 -m uvicorn src.app:app --host 0.0.0.0 --port 5004

# Interactive API docs
open http://localhost:5003/docs
```

---

## Running Tests

```bash
cd fetcher
pip install -e ".[dev]"
python3 -m pytest tests/ -v
```

All tests use an in-memory SQLite database — fast and isolated.

---

## Systemd Service

The service is deployed as `clawtower-fetcher`:

```bash
# Status
systemctl status clawtower-fetcher

# Start / stop / restart
systemctl start clawtower-fetcher
systemctl stop clawtower-fetcher
systemctl restart clawtower-fetcher

# View logs
journalctl -u clawtower-fetcher -f

# Enable/disable on boot
systemctl enable clawtower-fetcher
systemctl disable clawtower-fetcher
```

Service file: `/etc/systemd/system/clawtower-fetcher.service`

---

## Architecture

```
fetcher/
  src/
    config.py          # env-based config: DB_PATH, HOST, PORT
    app.py             # FastAPI app factory
    routes/
      sessions.py      # /sessions endpoints
      workflows.py     # /workflows endpoints
      states.py        # /states endpoints
      skills.py        # /skills endpoints
      cross_link.py    # /cross-link endpoint
  tests/
    test_sessions.py
    test_workflows.py
    test_states.py
    test_skills.py
    test_cross_link.py
```

The fetcher depends on `db-crud` for all storage access — no raw SQL. This keeps the separation clean between execution and observability consumers.
