"""Engine end to end on fakes (TDD §10 "Engine integration" and "Unit: nodes")."""

import pytest
from engine_helpers import ANSWER, jd, resume, rig

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.engine import InvalidState, ReportNotReady, SessionNotFound, SetupError
from intvia.events import AnswerEvent, ControlEvent, SilenceEvent
from intvia.records import Report
from intvia.schemas import BodyMetrics

NUDGE1 = SilenceEvent(phase="pre_answer", seconds=12, rung=1)
NUDGE2 = SilenceEvent(phase="pre_answer", seconds=12, rung=2)
MOVE_ON = SilenceEvent(phase="pre_answer", seconds=12, rung=3)


@pytest.mark.parametrize("level", ["intern", "sde1", "sde2"])
def test_full_interview_at_each_level_ends_with_a_valid_report(
    policy: PolicyConfig, levels: LevelsConfig, level: str
) -> None:
    r = rig(policy, levels)
    turn = r.start(level)
    assert turn.kind == "greeting" and turn.remaining_s == 1800
    for _ in range(120):
        r.clock.tick(40)
        turn = r.engine.send(r.sid, AnswerEvent(text=ANSWER))
        if turn.done:
            break
    assert turn.kind == "closing" and turn.done
    report = r.reports[r.sid]
    assert Report.model_validate_json(report.model_dump_json()) == report
    assert report.header.level == level and 0 <= report.header.overall_score <= 100
    assert report.header.duration_s <= 1800  # ends by 30:00
    with pytest.raises(SessionNotFound):  # purged after on_report (FR-42)
        r.engine.status(r.sid)


def test_silence_ladder_makes_no_llm_or_tts_calls_then_switches(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    r = rig(policy, levels)
    r.start()
    first = r.engine.send(r.sid, AnswerEvent(text=ANSWER))  # warm-up -> first topic
    topic = r.state()["current_topic"]
    calls, tts = len(r.llm.calls), r.tts.calls
    n1 = r.engine.send(r.sid, NUDGE1)
    n2 = r.engine.send(r.sid, NUDGE2)
    assert (n1.kind, n1.text) == ("nudge", policy.lines.nudge1)
    assert n2.kind == "nudge" and n2.text == first.silence_plan.nudge2_text  # type: ignore[union-attr]
    assert n1.silence_plan is None and n2.audio_mp3 is not None  # pre-voiced rephrase
    assert (len(r.llm.calls), r.tts.calls) == (calls, tts)  # NFR-03: no LLM, no TTS
    moved = r.engine.send(r.sid, MOVE_ON)
    state = r.state()
    assert moved.kind == "bridge" and state["current_topic"] != topic
    assert state["topic_states"][topic].status == "struggling"
    no_answer = next(e for e in state["history"] if e.no_answer)
    assert (no_answer.nudges, no_answer.signals.P) == (2, 0)


def test_repeat_and_mid_answer_records_make_no_calls(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    r = rig(policy, levels)
    r.start()
    q = r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    calls, tts = len(r.llm.calls), r.tts.calls
    again = r.engine.send(r.sid, ControlEvent(action="repeat"))
    record = r.engine.send(r.sid, SilenceEvent(phase="mid_answer", seconds=5, rung=1))
    assert (again.text, again.kind, again.audio_mp3) == (q.text, q.kind, q.audio_mp3)
    assert (record.kind, record.text, record.audio_mp3) == ("backchannel", "", None)
    assert (len(r.llm.calls), r.tts.calls) == (calls, tts)
    assert r.state()["history"][-1].events[-1]["phase"] == "mid_answer"


def test_wrap_when_two_minutes_or_less_remain(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.start()
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    r.clock.tick(1800 - 120)
    turn = r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    assert (turn.kind, turn.done, turn.text) == ("closing", True, policy.lines.closing)
    assert r.reports[r.sid].header.duration_s == 1680


def test_skip_and_end(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.start()
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    skipped = r.engine.send(r.sid, ControlEvent(action="skip"))
    assert skipped.kind == "bridge"
    assert any(e.skipped for e in r.state()["history"])
    end = r.engine.send(r.sid, ControlEvent(action="end"))
    assert end.done and any(q.skipped for q in r.reports[r.sid].questions)


def test_body_metrics_are_stored_but_never_change_moves(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    body = BodyMetrics(
        frames=100, face_frames=10, eye_contact_frames=0, look_away_events=40,
        head_motion_mean=0.9, posture_shifts=50, expr={"tense": 100}, answer_s=60,
    )  # fmt: skip
    runs = []
    for metrics in (None, body):
        r = rig(policy, levels)
        r.start()
        texts = []
        for _ in range(6):
            r.clock.tick(40)
            texts.append(r.engine.send(r.sid, AnswerEvent(text=ANSWER, body_metrics=metrics)).text)
        runs.append((texts, [e.move for e in r.state()["history"]]))
        if metrics is not None:
            assert r.state()["history"][1].body_metrics == body
    assert runs[0] == runs[1]


def test_setup_failures(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    with pytest.raises(SetupError, match="unsupported_role"):
        r.start("sde1", jd_name="nurse")  # FR-53
    with pytest.raises(SessionNotFound):
        r.engine.status(r.sid)  # failed setup leaves nothing behind
    with pytest.raises(SetupError, match="resume_unreadable"):
        r.engine.start(b"%PDF-broken", "x.pdf", "x" * 300, "sde1", session_id="s")
    with pytest.raises(SetupError, match="jd_too_short"):
        r.engine.start(b"", "x.pdf", "short", "sde1", session_id="s")
    r.llm.queue("ParsedInputs", "not json", "{}")
    with pytest.raises(SetupError, match="provider_unavailable"):
        r.start()


def test_status_report_and_state_errors(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.engine.start(resume(), "r.pdf", jd(), "sde1", session_id=r.sid)
    assert r.engine.status(r.sid).status == "ready"
    r.engine.begin(r.sid)
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    info = r.engine.status(r.sid)
    assert (info.status, info.last_transcript, info.scored_answers) == ("in_progress", ANSWER, 0)
    with pytest.raises(ReportNotReady):
        r.engine.report(r.sid)
    r.engine.delete(r.sid)
    with pytest.raises(SessionNotFound):
        r.engine.send(r.sid, NUDGE1)


def test_events_after_closing_are_invalid(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.engine.on_report = None  # keep the session to inspect it
    r.start()
    r.engine.send(r.sid, ControlEvent(action="end"))
    assert r.engine.status(r.sid).status == "done"
    assert r.engine.report(r.sid).header.label in ("Ready", "Almost there", "Needs practice")
    with pytest.raises(InvalidState):
        r.engine.send(r.sid, {"type": "control", "action": "end"})
