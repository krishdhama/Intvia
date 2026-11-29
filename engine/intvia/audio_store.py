"""Interviewer audio for one session (TDD §7 `turn_audio`, v1.1 C5). Never in graph state."""

from typing import Literal, Protocol

import psycopg

AudioKind = Literal["question", "rephrase"]


class AudioStore(Protocol):
    def put(self, session_id: str, ref: str, kind: AudioKind, mp3: bytes) -> None: ...
    def get(self, session_id: str, ref: str) -> bytes | None: ...
    def delete_session(self, session_id: str) -> None: ...


class InMemoryAudioStore:
    def __init__(self) -> None:
        self.data: dict[tuple[str, str], bytes] = {}

    def put(self, session_id: str, ref: str, kind: AudioKind, mp3: bytes) -> None:
        self.data[(session_id, ref)] = mp3

    def get(self, session_id: str, ref: str) -> bytes | None:
        return self.data.get((session_id, ref))

    def delete_session(self, session_id: str) -> None:
        for key in [k for k in self.data if k[0] == session_id]:
            del self.data[key]


class PostgresAudioStore:
    """Rows reference `sessions(id)`, so the API inserts the session row first."""

    def __init__(self, conn: psycopg.Connection[tuple[object, ...]]) -> None:
        self.conn = conn

    def put(self, session_id: str, ref: str, kind: AudioKind, mp3: bytes) -> None:
        self.conn.execute(
            "INSERT INTO turn_audio (session_id, ref, kind, mp3) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (session_id, ref) DO UPDATE SET mp3 = EXCLUDED.mp3",
            (session_id, ref, kind, mp3),
        )

    def get(self, session_id: str, ref: str) -> bytes | None:
        row = self.conn.execute(
            "SELECT mp3 FROM turn_audio WHERE session_id = %s AND ref = %s", (session_id, ref)
        ).fetchone()
        return bytes(row[0]) if row else None  # type: ignore[call-overload]

    def delete_session(self, session_id: str) -> None:
        self.conn.execute("DELETE FROM turn_audio WHERE session_id = %s", (session_id,))
