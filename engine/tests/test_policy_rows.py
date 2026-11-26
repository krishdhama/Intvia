"""One case per policy row (TDD §3.6), plus the topic cap, warm-up and the C3 case."""

from typing import Any

import pytest
from policy_helpers import decide, make_ctx, sig

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.events import ControlEvent, SilenceEvent
from intvia.logic.policy import AnswerOutcome, Event

ANSWER = "answer"


def silence(rung: int, phase: str = "pre_answer") -> SilenceEvent:
    return SilenceEvent(phase=phase, seconds=12, rung=rung)


def answer(intent: str = ANSWER, empty: bool = False, **signals: float) -> AnswerOutcome:
    return AnswerOutcome(intent=intent, empty=empty, signals=sig(**signals))


# (id, event, context overrides, rule, move, kind, topic after, current topic's state after)
ROWS: list[tuple[str, Event, dict[str, Any], str, str | None, str | None, str | None, dict[str, Any]]] = [
    ("R mid-answer pause", silence(1, "mid_answer"), {}, "R", None, "backchannel", "caching", {}),
    ("0 repeat", ControlEvent(action="repeat"), {}, "0", "REPEAT", None, "caching", {}),
    ("0 skip", ControlEvent(action="skip"), {}, "0", "SWITCH", "bridge", "hashing", {"status": "solid"}),
    ("0 end", ControlEvent(action="end"), {}, "0", "WRAP", "closing", None, {"status": "solid"}),
    ("1 time up (answer)", answer(P=0.9), {"remaining": 120}, "1", "WRAP", "closing", None, {}),
    ("1 time up (silence)", silence(3), {"remaining": 100}, "1", "WRAP", "closing", None, {}),
    ("2 third silence", silence(3), {}, "2", "SWITCH", "bridge", "hashing", {"status": "struggling", "scored": 2}),
    ("3 first silence", silence(1), {}, "3", "NUDGE", "nudge", "caching", {}),
    ("3 second silence", silence(2), {}, "3", "NUDGE", "nudge", "caching", {}),
    ("4 clarification", answer("clarification_request"), {}, "4", "CLARIFY_BACK", "follow_up", "caching", {"turns": 1}),
    ("4 meta request", answer("meta_request"), {}, "4", "CLARIFY_BACK", "follow_up", "caching", {}),
    ("5 don't know", answer("dont_know", K=0), {}, "5", "SCAFFOLD", "follow_up", "caching", {"rung": 1, "scaffolds": 1}),
    ("5 off topic", answer("off_topic"), {}, "5", "SCAFFOLD", "follow_up", "caching", {"scaffolds": 1}),
    ("5 empty", answer(empty=True), {}, "5", "SCAFFOLD", "follow_up", "caching", {"scaffolds": 1}),
    ("6 stuck after scaffold", answer("dont_know"), {"scaffolds": 1}, "6", "SWITCH", "bridge", "hashing", {"status": "struggling"}),
    ("6 low topic score", answer(P=0.3), {"scored": 2, "score_ema": 0.35}, "6", "SWITCH", "bridge", "hashing", {"status": "struggling"}),
    ("7 confidently wrong", answer(K=0.2, C=0.8, P=0.44), {}, "7", "CHALLENGE", "follow_up", "caching", {"rung": 2}),
    ("8 strong below max", answer(P=0.8), {}, "8", "DEEPEN", "follow_up", "caching", {"rung": 3}),
    ("9 strong at max", answer(P=0.8), {"rung": 3}, "9", "SWITCH", "bridge", "hashing", {"status": "mastered"}),
    ("9 sde2 ceiling", answer(P=0.8), {"level": "sde2", "rung": 4}, "9-ceiling", "CHALLENGE", "follow_up", "caching", {"ceiling_challenged": True}),
    ("9 sde2 after ceiling", answer(P=0.8), {"level": "sde2", "rung": 4, "ceiling_challenged": True}, "9", "SWITCH", "bridge", "project_x", {"status": "mastered"}),
    ("10 vague", answer(S=0.3), {}, "10", "PROBE", "follow_up", "caching", {}),
    ("11 middling", answer(), {}, "11", "LATERAL", "follow_up", "caching", {"laterals": 1}),
    ("11 third lateral", answer(), {"laterals": 2}, "11", "SWITCH", "bridge", "hashing", {"status": "solid"}),
    ("cap on turns", answer(P=0.8), {"turns": 5}, "8+cap", "SWITCH", "bridge", "hashing", {"status": "solid", "rung": 2}),
    ("cap on time", answer(S=0.3), {"time_used_s": 300}, "10+cap", "SWITCH", "bridge", "hashing", {"status": "solid"}),
]  # fmt: skip


@pytest.mark.parametrize(
    ("event", "overrides", "rule", "move", "kind", "topic", "after"),
    [row[1:] for row in ROWS],
    ids=[row[0] for row in ROWS],
)
def test_policy_row(
    policy: PolicyConfig,
    levels: LevelsConfig,
    event: Event,
    overrides: dict[str, Any],
    rule: str,
    move: str | None,
    kind: str | None,
    topic: str | None,
    after: dict[str, Any],
) -> None:
    ctx = make_ctx(**overrides)
    d = decide(ctx, event, policy, levels)
    assert (d.rule, d.move, d.kind, d.topic) == (rule, move, kind, topic)
    caching = d.topic_states["caching"]
    for field, value in after.items():
        assert getattr(caching, field) == value, field


def test_silence_rungs_set_and_reset(policy: PolicyConfig, levels: LevelsConfig) -> None:
    ctx = make_ctx()
    assert decide(ctx, silence(1, "mid_answer"), policy, levels).silence_rung is None
    assert decide(ctx, silence(1), policy, levels).silence_rung == 1
    assert decide(ctx, silence(2), policy, levels).silence_rung == 2
    third = decide(ctx, silence(3), policy, levels)
    assert (third.silence_rung, third.no_answer) == (0, True)
    assert decide(ctx, ControlEvent(action="repeat"), policy, levels).silence_rung == 0


def test_third_silence_folds_zero_into_topic_score(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    d = decide(make_ctx(score_ema=0.6), silence(3), policy, levels)
    assert d.topic_states["caching"].score_ema == pytest.approx(0.3)  # 0.5*0 + 0.5*0.6


def test_skip_is_flagged(policy: PolicyConfig, levels: LevelsConfig) -> None:
    d = decide(make_ctx(), ControlEvent(action="skip"), policy, levels)
    assert (d.skipped, d.no_answer) == (True, False)


def test_skip_on_unscored_topic_is_struggling(policy: PolicyConfig, levels: LevelsConfig) -> None:
    ctx = make_ctx(scored=0, turns=0, score_ema=None)
    d = decide(ctx, ControlEvent(action="skip"), policy, levels)
    assert d.topic_states["caching"].status == "struggling"


# --- v1.1 C3: CHALLENGE is reachable on a confidently wrong first answer ----------------


def test_c3_first_answer_confidently_wrong_is_challenged(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    # P = 0.6*0.2 + 0.4*0.8 = 0.44. First scored answer on the topic: EMA = P, scored = 1.
    ctx = make_ctx(scored=1, turns=1, score_ema=0.44)
    d = decide(ctx, answer(K=0.2, C=0.8, P=0.44), policy, levels)
    assert (d.move, d.rule) == ("CHALLENGE", "7")


def test_c3_guard_holds_even_when_first_score_is_below_040(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    # K=0.1, C=0.7 -> P = 0.06 + 0.28 = 0.34 < 0.40, but only 1 scored answer: still CHALLENGE.
    first = make_ctx(scored=1, turns=1, score_ema=0.34)
    assert decide(first, answer(K=0.1, C=0.7, P=0.34), policy, levels).move == "CHALLENGE"
    # Second such answer: EMA 0.34 with 2 scored answers -> rule 6 SWITCH.
    second = make_ctx(scored=2, turns=2, score_ema=0.34)
    assert decide(second, answer(K=0.1, C=0.7, P=0.34), policy, levels).rule == "6"


# --- Warm-up (A-4) ----------------------------------------------------------------------


def test_warmup_answer_switches_to_first_topic(policy: PolicyConfig, levels: LevelsConfig) -> None:
    d = decide(make_ctx(current=None), answer(), policy, levels)
    assert (d.rule, d.move, d.kind, d.topic) == ("warmup", "SWITCH", "question", "caching")
    entered = d.topic_states["caching"]
    assert (entered.status, entered.rung) == ("active", 2)  # entry rung


def test_warmup_silence_moves_on_without_scoring(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    d = decide(make_ctx(current=None), silence(3), policy, levels)
    assert (d.rule, d.move, d.topic, d.no_answer) == ("2", "SWITCH", "caching", True)
    assert d.topic_states["caching"].scored == 0


def test_warmup_clarification_is_answered(policy: PolicyConfig, levels: LevelsConfig) -> None:
    d = decide(make_ctx(current=None), answer("clarification_request"), policy, levels)
    assert d.move == "CLARIFY_BACK"


def test_scored_answer_without_signals_is_rejected(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    with pytest.raises(ValueError, match="needs signals"):
        decide(make_ctx(), AnswerOutcome(intent="answer"), policy, levels)


def test_inputs_are_not_mutated(policy: PolicyConfig, levels: LevelsConfig) -> None:
    ctx = make_ctx()
    before = ctx.model_dump()
    decide(ctx, answer(P=0.8), policy, levels)  # DEEPEN changes the rung in the copy
    decide(ctx, ControlEvent(action="skip"), policy, levels)
    assert ctx.model_dump() == before
