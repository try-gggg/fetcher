"""
conftest.py — Shared test fixtures for the fetcher test suite.

All tests use an in-memory SQLite database so they are fast and isolated.
The fetcher is configured via environment variables to point at the in-memory
DB; we monkey-patch the config module so routes pick it up.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from db_crud.sqlite.connection import _apply_schema
from db_crud.sqlite.sessions import SQLiteSessionRepo
from db_crud.sqlite.states import SQLiteStateRepo
from db_crud.sqlite.skills import SQLiteSkillRepo


@pytest.fixture(scope="function")
def tmp_db(tmp_path: Path) -> Path:
    """Create a temporary SQLite DB with the full schema applied."""
    db_file = tmp_path / "test.db"
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    _apply_schema(conn)
    conn.commit()
    conn.close()
    return db_file


@pytest.fixture(scope="function")
def client(tmp_db: Path, monkeypatch):
    """TestClient with DB_PATH pointed at the temporary database."""
    monkeypatch.setenv("DB_PATH", str(tmp_db))

    # Reload config so the env var is picked up
    import importlib
    import src.config as cfg_module
    monkeypatch.setattr(cfg_module, "DB_PATH", tmp_db)

    # Also patch each route module's DB_PATH reference
    import src.routes.sessions as sessions_mod
    import src.routes.workflows as workflows_mod
    import src.routes.states as states_mod
    import src.routes.skills as skills_mod
    import src.routes.cross_link as cross_link_mod

    for mod in (sessions_mod, workflows_mod, states_mod, skills_mod, cross_link_mod):
        monkeypatch.setattr(mod, "DB_PATH", tmp_db, raising=False)

    from src.app import create_app
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="function")
def session_repo(tmp_db: Path):
    """A SQLiteSessionRepo connected to the tmp DB."""
    repo = SQLiteSessionRepo(db_path=tmp_db)
    yield repo
    repo.commit()
    repo.close()


@pytest.fixture(scope="function")
def state_repo(tmp_db: Path):
    """A SQLiteStateRepo connected to the tmp DB."""
    repo = SQLiteStateRepo(db_path=tmp_db)
    yield repo
    repo.commit()
    repo.close()


@pytest.fixture(scope="function")
def skill_repo(tmp_db: Path):
    """A SQLiteSkillRepo connected to the tmp DB."""
    repo = SQLiteSkillRepo(db_path=tmp_db)
    yield repo
    repo.commit()
    repo.close()
