"""Server-side VA OAuth pending-state & bearer token store (SQLite locally, Firestore on Cloud Run)."""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from app.config import Settings
from app.services.va_sandbox.models import VAProvider


class VAOAuthTokenStore:
    """Persists single-use PKCE pending states and server-side VA bearer tokens keyed by session_id.

    Tokens are NEVER returned to browser localStorage or JavaScript.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.db_path = Path(settings.offline_sqlite_path)
        self._firestore = self._maybe_init_firestore()
        if self._firestore is None:
            self._init_sqlite()

    def _maybe_init_firestore(self) -> Any | None:
        backend = self.settings.state_store_backend
        use_gcp = backend == "gcp" or (
            backend == "auto"
            and self.settings.demo_mode.upper() == "LIVE"
            and bool(os.getenv("K_SERVICE"))
        )
        if not use_gcp:
            return None
        try:
            from google.cloud import firestore  # type: ignore[import-untyped]

            return firestore.Client(
                project=self.settings.gcp_project_id,
                database=self.settings.firestore_database,
            )
        except Exception:
            return None

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_sqlite(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS va_oauth_pending_states (
                    state TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    code_verifier TEXT NOT NULL,
                    redirect_uri TEXT NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS va_oauth_tokens (
                    session_id TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    access_token TEXT NOT NULL,
                    refresh_token TEXT NOT NULL,
                    token_type TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (session_id, provider)
                )
                """
            )
            conn.commit()

    # ------------------------------------------------------------------
    # PKCE Pending State (single-use, 10-minute TTL)
    # ------------------------------------------------------------------
    def save_pending_state(
        self,
        *,
        state: str,
        session_id: str,
        provider: VAProvider,
        code_verifier: str,
        redirect_uri: str,
        ttl_seconds: int = 600,
    ) -> None:
        expires_at = time.time() + ttl_seconds
        if self._firestore is not None:
            self._firestore.collection("va_oauth_pending_states").document(state).set(
                {
                    "state": state,
                    "session_id": session_id,
                    "provider": provider,
                    "code_verifier": code_verifier,
                    "redirect_uri": redirect_uri,
                    "expires_at": expires_at,
                }
            )
            return

        with self._connect() as conn:
            conn.execute("DELETE FROM va_oauth_pending_states WHERE expires_at < ?", (time.time(),))
            conn.execute(
                """
                INSERT OR REPLACE INTO va_oauth_pending_states
                    (state, session_id, provider, code_verifier, redirect_uri, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (state, session_id, provider, code_verifier, redirect_uri, expires_at),
            )
            conn.commit()

    def consume_pending_state(
        self,
        *,
        state: str,
        session_id: str,
        provider: VAProvider,
    ) -> dict[str, Any] | None:
        """Atomically fetch and delete a pending state if it matches session_id, provider, and TTL."""
        now = time.time()
        if self._firestore is not None:
            doc_ref = self._firestore.collection("va_oauth_pending_states").document(state)
            snap = doc_ref.get()
            if not snap.exists:
                return None
            rec = snap.to_dict() or {}
            doc_ref.delete()
            if (
                rec.get("session_id") != session_id
                or rec.get("provider") != provider
                or float(rec.get("expires_at") or 0) < now
            ):
                return None
            return rec

        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM va_oauth_pending_states WHERE state = ?",
                (state,),
            ).fetchone()
            conn.execute("DELETE FROM va_oauth_pending_states WHERE state = ?", (state,))
            conn.commit()
            if row is None:
                return None
            rec = dict(row)
            if (
                rec["session_id"] != session_id
                or rec["provider"] != provider
                or float(rec["expires_at"]) < now
            ):
                return None
            return rec

    # ------------------------------------------------------------------
    # Server-Side OAuth Bearer Tokens (never exposed to browser JS)
    # ------------------------------------------------------------------
    def save_tokens(
        self,
        *,
        session_id: str,
        provider: VAProvider,
        access_token: str,
        refresh_token: str = "",
        token_type: str = "Bearer",
        scope: str = "",
        expires_in: int = 300,
    ) -> None:
        now = time.time()
        expires_at = now + max(int(expires_in), 30)
        if self._firestore is not None:
            doc_id = f"{session_id}__{provider}"
            self._firestore.collection("va_oauth_tokens").document(doc_id).set(
                {
                    "session_id": session_id,
                    "provider": provider,
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "token_type": token_type,
                    "scope": scope,
                    "expires_at": expires_at,
                    "updated_at": now,
                }
            )
            return

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO va_oauth_tokens
                    (session_id, provider, access_token, refresh_token, token_type, scope, expires_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    provider,
                    access_token,
                    refresh_token,
                    token_type,
                    scope,
                    expires_at,
                    now,
                ),
            )
            conn.commit()

    def get_access_token(self, *, session_id: str, provider: VAProvider) -> str | None:
        """Return active server-side access token if unexpired, else None."""
        now = time.time()
        if self._firestore is not None:
            doc_id = f"{session_id}__{provider}"
            snap = self._firestore.collection("va_oauth_tokens").document(doc_id).get()
            if not snap.exists:
                return None
            rec = snap.to_dict() or {}
            if float(rec.get("expires_at") or 0) <= now:
                return None
            return str(rec.get("access_token") or "") or None

        with self._connect() as conn:
            row = conn.execute(
                "SELECT access_token, expires_at FROM va_oauth_tokens WHERE session_id = ? AND provider = ?",
                (session_id, provider),
            ).fetchone()
            if row is None or float(row["expires_at"]) <= now:
                return None
            return str(row["access_token"])

    def get_connection_status(self, *, session_id: str) -> dict[str, dict[str, Any]]:
        """Return non-secret boolean connection status & expiry timestamps per provider."""
        now = time.time()
        result: dict[str, dict[str, Any]] = {}
        for provider in ("verification", "claims"):
            expires_at: float | None = None
            scope = ""
            if self._firestore is not None:
                snap = (
                    self._firestore.collection("va_oauth_tokens")
                    .document(f"{session_id}__{provider}")
                    .get()
                )
                if snap.exists:
                    rec = snap.to_dict() or {}
                    expires_at = float(rec.get("expires_at") or 0)
                    scope = str(rec.get("scope") or "")
            else:
                with self._connect() as conn:
                    row = conn.execute(
                        "SELECT expires_at, scope FROM va_oauth_tokens WHERE session_id = ? AND provider = ?",
                        (session_id, provider),
                    ).fetchone()
                    if row is not None:
                        expires_at = float(row["expires_at"])
                        scope = str(row["scope"] or "")

            connected = bool(expires_at and expires_at > now)
            result[provider] = {
                "connected": connected,
                "expires_in_seconds": max(0, int(expires_at - now)) if connected and expires_at else 0,
                "scope": scope if connected else "",
            }
        return result

    def clear_tokens(self, *, session_id: str, provider: VAProvider) -> None:
        if self._firestore is not None:
            self._firestore.collection("va_oauth_tokens").document(f"{session_id}__{provider}").delete()
            return
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM va_oauth_tokens WHERE session_id = ? AND provider = ?",
                (session_id, provider),
            )
            conn.commit()
