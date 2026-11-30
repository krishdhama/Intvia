"""Postgres audio store and PostgresSaver (run with TEST_DATABASE_URL; skipped otherwise)."""

import os
import uuid

import psycopg
import pytest
from engine_helpers import ANSWER, rig

from intvia.audio_store import PostgresAudioStore
from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.events import AnswerEvent
from intvia.graph.build import postgres_saver

pytestmark = pytest.mark.pg
Conn = psycopg.Connection[tuple[object, ...]]


def test_postgres_audio_store(pg_conn: Conn) -> None:
    sid = str(uuid.uuid4())
    pg_conn.execute(
        "INSERT INTO sessions (id, ip_hash, level, status) VALUES (%s, 'h', 'sde1', 'ready')",
        (sid,),
    )
    store = PostgresAudioStore(pg_conn)
    store.put(sid, "t1", "question", b"\xff\xfb1")
    store.put(sid, "t1", "question", b"\xff\xfb2")  # upsert
    assert store.get(sid, "t1") == b"\xff\xfb2" and store.get(sid, "nope") is None
    store.delete_session(sid)
    assert store.get(sid, "t1") is None


def test_interview_checkpoints_in_postgres(policy: PolicyConfig, levels: LevelsConfig) -> None:
    saver = postgres_saver(os.environ["TEST_DATABASE_URL"])
    r = rig(policy, levels, checkpointer=saver)
    r.start()
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    assert r.engine.status(r.sid).status == "in_progress"
    r.engine.delete(r.sid)
    assert saver.get_tuple(r.engine._cfg(r.sid)) is None
