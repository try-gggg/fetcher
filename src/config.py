"""
config.py — Environment-based configuration for the fetcher API.
"""

from __future__ import annotations

import os
from pathlib import Path

# Database path — defaults to the shared ClawTower data directory
DB_PATH: Path = Path(
    os.environ.get(
        "DB_PATH",
        str(Path(__file__).parent.parent.parent.parent / "data" / "clawtower.db"),
    )
)

# Server bind settings
HOST: str = os.environ.get("HOST", "0.0.0.0")
PORT: int = int(os.environ.get("PORT", "5003"))
