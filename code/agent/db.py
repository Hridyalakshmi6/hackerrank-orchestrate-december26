from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "dataset"

def connect(name: str) -> sqlite3.Connection:
    con = sqlite3.connect(DATASET / name)
    con.row_factory = sqlite3.Row
    return con

def rows(con: sqlite3.Connection, sql: str, args: Iterable[Any] = ()) -> list[dict[str, Any]]:
    cur = con.execute(sql, tuple(args))
    return [dict(r) for r in cur.fetchall()]

def one(con: sqlite3.Connection, sql: str, args: Iterable[Any] = ()) -> dict[str, Any] | None:
    cur = con.execute(sql, tuple(args))
    r = cur.fetchone()
    return dict(r) if r else None