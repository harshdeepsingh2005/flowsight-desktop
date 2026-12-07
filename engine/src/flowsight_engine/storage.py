"""SQLite persistence for task history, steps, tool invocations, and verification results."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .agent import AgentStep, VerificationResult


class TaskHistoryStore:
    """Local SQLite store with foreign keys, UTC timestamps, and user deletion controls."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    goal TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS task_steps (
                    step_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
                    step_index INTEGER NOT NULL,
                    tool_name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    risk TEXT NOT NULL,
                    approved INTEGER NOT NULL,
                    expected_outcome TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS verification_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
                    step_id TEXT NOT NULL REFERENCES task_steps(step_id) ON DELETE CASCADE,
                    status TEXT NOT NULL,
                    evidence_summary TEXT NOT NULL,
                    checked_at TEXT NOT NULL
                );
                """
            )

    def save_task(
        self,
        task_id: str,
        goal: str,
        status: str,
        steps: list[AgentStep],
        verifications: list[VerificationResult],
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tasks (task_id, goal, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET status=excluded.status, updated_at=excluded.updated_at
                """,
                (task_id, goal, status, now, now),
            )
            conn.execute("DELETE FROM task_steps WHERE task_id = ?", (task_id,))
            for idx, step in enumerate(steps):
                conn.execute(
                    """
                    INSERT INTO task_steps (step_id, task_id, step_index, tool_name, description, risk, approved, expected_outcome)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        step.step_id,
                        task_id,
                        idx,
                        step.tool_name,
                        step.description,
                        step.risk.value,
                        1 if step.approved else 0,
                        step.expected_outcome,
                    ),
                )
            for ver in verifications:
                conn.execute(
                    """
                    INSERT INTO verification_results (task_id, step_id, status, evidence_summary, checked_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        task_id,
                        ver.step_id,
                        ver.status,
                        ver.evidence_summary,
                        ver.checked_at.isoformat(),
                    ),
                )

    def list_tasks(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT task_id, goal, status, created_at, updated_at FROM tasks ORDER BY updated_at DESC").fetchall()
            return [dict(r) for r in rows]

    def delete_task(self, task_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM tasks WHERE task_id = ?", (task_id,))

    def clear_all(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM tasks")
