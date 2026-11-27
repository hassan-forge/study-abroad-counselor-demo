"""Persist qualified leads and notify the sales team.

SQLite keeps the demo self-contained. The webhook is how the lead reaches a
real CRM (HubSpot, Zoho, a Google Sheet via n8n, and so on).
"""

import json
import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import httpx

from app.schemas import LeadAssessment, StudentProfile

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    session_id  TEXT PRIMARY KEY,
    email       TEXT,
    status      TEXT NOT NULL,
    score       INTEGER NOT NULL,
    profile     TEXT NOT NULL,
    reasons     TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
)
"""


class LeadStore:
    def __init__(self, path: Path | str, webhook_url: str | None = None):
        self.path = str(path)
        self.webhook_url = webhook_url
        with self._connect() as conn:
            conn.execute(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def save(self, session_id: str, profile: StudentProfile, lead: LeadAssessment) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO leads (session_id, email, status, score, profile, reasons,
                                   created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    email = excluded.email, status = excluded.status,
                    score = excluded.score, profile = excluded.profile,
                    reasons = excluded.reasons, updated_at = excluded.updated_at
                """,
                (
                    session_id,
                    profile.email,
                    lead.status,
                    lead.score,
                    profile.model_dump_json(),
                    json.dumps(lead.reasons),
                    now,
                    now,
                ),
            )
        self._notify(session_id, profile, lead)

    def _notify(self, session_id: str, profile: StudentProfile, lead: LeadAssessment) -> None:
        if not self.webhook_url:
            return
        payload = {
            "session_id": session_id,
            "score": lead.score,
            "status": lead.status,
            "reasons": lead.reasons,
            "profile": profile.model_dump(),
        }
        try:
            httpx.post(self.webhook_url, json=payload, timeout=5).raise_for_status()
        except httpx.HTTPError as exc:
            # The lead is already saved locally; a CRM outage must not break the chat.
            log.error("CRM webhook failed for %s: %s", session_id, exc)

    def list(self, status: str | None = None) -> list[dict]:
        query = "SELECT * FROM leads"
        params: tuple = ()
        if status:
            query += " WHERE status = ?"
            params = (status,)
        query += " ORDER BY updated_at DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                **dict(row),
                "profile": json.loads(row["profile"]),
                "reasons": json.loads(row["reasons"]),
            }
            for row in rows
        ]
