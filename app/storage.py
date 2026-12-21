from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from app.schemas import RunRecord

_SECRET_PATTERNS = [
    re.compile(
        r"(?i)(authorization\s*[:=]\s*)(?:(?:bearer|basic)\s+)?([^\s,;]+)"
    ),
    re.compile(r"(?i)(bearer\s+)([A-Za-z0-9._\-]+)"),
    re.compile(r"(?i)(api[_-]?key\s*[:=]\s*)([^\s,;]+)"),
    re.compile(r"(?i)(x-api-key\s*[:=]\s*)([^\s,;]+)"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
]


def sanitize_error(text: str, max_length: int = 1000) -> str:
    sanitized = text
    for index, pattern in enumerate(_SECRET_PATTERNS):
        if index == len(_SECRET_PATTERNS) - 1:
            sanitized = pattern.sub("[REDACTED]", sanitized)
        else:
            sanitized = pattern.sub(r"\1[REDACTED]", sanitized)
    if len(sanitized) > max_length:
        sanitized = sanitized[: max_length - 3] + "..."
    return sanitized


class SQLiteStorage:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.db_path))
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    execution_mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    completed_at TEXT,
                    model_configuration_json TEXT NOT NULL,
                    charge_sheet_json TEXT NOT NULL,
                    record_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_executions (
                    run_id TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    agent_role TEXT NOT NULL,
                    name TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    output_json TEXT,
                    error TEXT,
                    started_at TEXT,
                    completed_at TEXT,
                    PRIMARY KEY (run_id, agent_id),
                    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
                )
                """
            )

    def save_run(self, record: RunRecord) -> None:
        sanitized_advocates = [
            agent.model_copy(
                update={"error": sanitize_error(agent.error) if agent.error else None}
            )
            for agent in record.advocates
        ]
        sanitized_judges = [
            agent.model_copy(
                update={"error": sanitize_error(agent.error) if agent.error else None}
            )
            for agent in record.judges
        ]
        sanitized_record = record.model_copy(
            update={"advocates": sanitized_advocates, "judges": sanitized_judges}
        )
        record_json = sanitized_record.model_dump_json()
        model_configuration_json = json.dumps(
            sanitized_record.model_configuration, sort_keys=True
        )
        charge_sheet_json = sanitized_record.charge_sheet.model_dump_json()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO runs (
                    run_id, case_id, execution_mode, status, created_at,
                    completed_at, model_configuration_json, charge_sheet_json,
                    record_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    case_id = excluded.case_id,
                    execution_mode = excluded.execution_mode,
                    status = excluded.status,
                    created_at = excluded.created_at,
                    completed_at = excluded.completed_at,
                    model_configuration_json = excluded.model_configuration_json,
                    charge_sheet_json = excluded.charge_sheet_json,
                    record_json = excluded.record_json
                """,
                (
                    sanitized_record.run_id,
                    sanitized_record.case_id,
                    sanitized_record.execution_mode,
                    sanitized_record.status,
                    sanitized_record.created_at,
                    sanitized_record.completed_at,
                    model_configuration_json,
                    charge_sheet_json,
                    record_json,
                ),
            )
            connection.execute(
                "DELETE FROM agent_executions WHERE run_id = ?",
                (sanitized_record.run_id,),
            )
            combined = list(sanitized_record.advocates) + list(
                sanitized_record.judges
            )
            for position, agent in enumerate(combined):
                output_json = (
                    agent.output.model_dump_json() if agent.output is not None else None
                )
                connection.execute(
                    """
                    INSERT INTO agent_executions (
                        run_id, agent_id, agent_role, name, position, status,
                        output_json, error, started_at, completed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sanitized_record.run_id,
                        agent.agent_id,
                        agent.agent_role,
                        agent.name,
                        position,
                        agent.status,
                        output_json,
                        sanitize_error(agent.error) if agent.error else None,
                        agent.started_at,
                        agent.completed_at,
                    ),
                )

    def get_run(self, run_id: str) -> RunRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT record_json FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        if row is None:
            return None
        return RunRecord.model_validate_json(row[0])

    def list_runs(self) -> list[RunRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT record_json FROM runs ORDER BY created_at DESC, rowid DESC"
            ).fetchall()
        return [RunRecord.model_validate_json(row[0]) for row in rows]
