"""Next-move policy (TDD §3.6): rows R and 0-11, first match wins, then the topic cap.

Never sees body metrics (FR-34): an answer reaches the policy only as an `AnswerOutcome`.
"""

from typing import Literal

from pydantic import BaseModel

from intvia.config.models import LevelProfile, PolicyConfig
from intvia.events import ControlEvent, Level, Move, SilenceEvent, TurnKind
from intvia.logic import timing
from intvia.logic.signals import record_scored
from intvia.schemas import Intent, Signals, Topic, TopicState, TopicStatus

STAY_MOVES: frozenset[Move] = frozenset({"SCAFFOLD", "CHALLENGE", "DEEPEN", "PROBE", "LATERAL"})
STUCK_INTENTS: frozenset[Intent] = frozenset({"dont_know", "off_topic"})  # off_topic: TDD row 5
NOT_SCORED: frozenset[Intent] = frozenset({"clarification_request", "meta_request"})


class AnswerOutcome(BaseModel):
    """What the policy sees of an answer: no transcript, no audio, no body metrics."""

    intent: Intent
    empty: bool = False  # empty transcript, treated like dont_know
    signals: Signals | None = None  # None only when the answer is not scored


class PolicyContext(BaseModel):
    level: Level
    remaining_s: int
    current_topic: str | None  # None during the warm-up (A-4)
    agenda: list[Topic]
    topic_states: dict[str, TopicState]
    extensions_done: int = 0


class Decision(BaseModel):
    rule: str  # the row that fired, e.g. "7" or "8+cap"; for logs and tests
    move: Move | None  # None: record only (row R)
    kind: TurnKind | None  # None: re-emit the last turn unchanged (REPEAT)
    topic: str | None  # topic after the move; None on WRAP and before an extension
    topic_states: dict[str, TopicState]  # updated copies; inputs are never mutated
    silence_rung: int | None = 0  # None: unchanged
    extend: bool = False  # run extend_agenda, then switch_topic()
    revisit: bool = False  # stretch revisit at the level's max rung (C1)
    budget_s: int | None = None  # trimmed budget for the new topic
    no_answer: bool = False  # feed the difficulty controller P = 0
    skipped: bool = False


Event = SilenceEvent | ControlEvent | AnswerOutcome


def choose_move(
    ctx: PolicyContext, event: Event, cfg: PolicyConfig, level: LevelProfile
) -> Decision:
    states = {name: ts.model_copy() for name, ts in ctx.topic_states.items()}
    cur = ctx.current_topic
    if isinstance(event, SilenceEvent) and event.phase == "mid_answer":
        return Decision(
            rule="R",
            move=None,
            kind="backchannel",
            topic=cur,
            topic_states=states,
            silence_rung=None,
        )
    if isinstance(event, ControlEvent):
        if event.action == "repeat":
            return Decision(rule="0", move="REPEAT", kind=None, topic=cur, topic_states=states)
        if event.action == "end":
            return _wrap(ctx, states, cfg, rule="0")
        return _leave_and_switch(ctx, states, None, cfg, level, rule="0", skipped=True)
    if ctx.remaining_s <= cfg.interview.wrap_remaining_s:
        return _wrap(ctx, states, cfg, rule="1")
    if isinstance(event, SilenceEvent):
        if event.rung == 3:
            if cur is not None:  # no answer: P = 0 enters the topic score (TDD §3.4)
                states[cur] = record_scored(states[cur], 0.0, cfg.signals.topic_ema_alpha)
            return _leave_and_switch(
                ctx, states, "struggling", cfg, level, rule="2", no_answer=True
            )
        return Decision(
            rule="3",
            move="NUDGE",
            kind="nudge",
            topic=cur,
            topic_states=states,
            silence_rung=event.rung,
        )
    if event.intent in NOT_SCORED:
        return Decision(
            rule="4", move="CLARIFY_BACK", kind="follow_up", topic=cur, topic_states=states
        )
    if cur is None:
        return _leave_and_switch(ctx, states, None, cfg, level, rule="warmup")
    if event.signals is None:
        raise ValueError("a scored answer needs signals")
    return _answer_move(ctx, cur, states, event, event.signals, cfg, level)


def switch_topic(ctx: PolicyContext, cfg: PolicyConfig, level: LevelProfile) -> Decision:
    """Re-run topic selection after extend_agenda; never extends twice in a row (A-3)."""
    states = {name: ts.model_copy() for name, ts in ctx.topic_states.items()}
    return _switch(ctx, states, cfg, level, rule="extended", allow_extend=False)


def _answer_move(
    ctx: PolicyContext,
    cur: str,
    states: dict[str, TopicState],
    event: AnswerOutcome,
    sig: Signals,
    cfg: PolicyConfig,
    level: LevelProfile,
) -> Decision:
    p = cfg.policy
    ts = states[cur]
    stuck = event.empty or event.intent in STUCK_INTENTS
    low_topic = ts.scored >= p.min_scored_for_topic_switch and (
        (ts.score_ema or 0.0) < p.stuck_topic_score
    )  # C3: needs >= 2 scored answers, so rule 7 can fire on a first answer
    status: TopicStatus | None = None
    move: Move
    if stuck and ts.scaffolds < p.max_scaffolds:
        move, rule = "SCAFFOLD", "5"
    elif stuck or low_topic:
        move, rule, status = "SWITCH", "6", "struggling"
    elif sig.K < p.confident_wrong.k_below and sig.C >= p.confident_wrong.c_at_least:
        move, rule = "CHALLENGE", "7"
    elif sig.P >= p.strong_p and ts.rung < level.max_rung:
        move, rule = "DEEPEN", "8"
    elif sig.P >= p.strong_p:
        if ctx.level == "sde2" and p.sde2_ceiling_challenge and not ts.ceiling_challenged:
            move, rule = "CHALLENGE", "9-ceiling"
        else:
            move, rule, status = "SWITCH", "9", "mastered"
    elif sig.S < p.probe_s_below:
        move, rule = "PROBE", "10"
    elif ts.laterals + 1 > p.max_laterals:
        move, rule = "SWITCH", "11"
    else:
        move, rule = "LATERAL", "11"

    budget = next(t.budget_s for t in ctx.agenda if t.name == cur)
    if move in STAY_MOVES and (ts.turns >= p.max_topic_turns or ts.time_used_s >= budget):
        move, rule, status = "SWITCH", f"{rule}+cap", None
    if move == "SWITCH":
        return _leave_and_switch(ctx, states, status, cfg, level, rule=rule)

    if move == "SCAFFOLD":
        ts.rung, ts.scaffolds = max(1, ts.rung - 1), ts.scaffolds + 1
    elif move == "DEEPEN":
        ts.rung += 1
    elif move == "LATERAL":
        ts.laterals += 1
    elif rule == "9-ceiling":
        ts.ceiling_challenged = True
    return Decision(rule=rule, move=move, kind="follow_up", topic=cur, topic_states=states)


def _leave(
    states: dict[str, TopicState], name: str | None, status: TopicStatus | None, cfg: PolicyConfig
) -> None:
    """Close a topic: the given status, else solid if EMA >= 0.6, else struggling."""
    if name is None:
        return
    ts = states[name]
    solid = ts.score_ema is not None and ts.score_ema >= cfg.policy.leave_solid_at_ema
    ts.status = status or ("solid" if solid else "struggling")


def _wrap(
    ctx: PolicyContext, states: dict[str, TopicState], cfg: PolicyConfig, *, rule: str
) -> Decision:
    _leave(states, ctx.current_topic, None, cfg)  # A-5
    return Decision(rule=rule, move="WRAP", kind="closing", topic=None, topic_states=states)


def _leave_and_switch(
    ctx: PolicyContext,
    states: dict[str, TopicState],
    status: TopicStatus | None,
    cfg: PolicyConfig,
    level: LevelProfile,
    *,
    rule: str,
    no_answer: bool = False,
    skipped: bool = False,
) -> Decision:
    _leave(states, ctx.current_topic, status, cfg)
    decision = _switch(ctx, states, cfg, level, rule=rule, allow_extend=True)
    return decision.model_copy(update={"no_answer": no_answer, "skipped": skipped})


def _switch(
    ctx: PolicyContext,
    states: dict[str, TopicState],
    cfg: PolicyConfig,
    level: LevelProfile,
    *,
    rule: str,
    allow_extend: bool,
) -> Decision:
    nxt = timing.next_topic(
        ctx.agenda,
        states,
        ctx.remaining_s,
        ctx.extensions_done,
        level.split,
        cfg,
        allow_extend=allow_extend,
        leaving=ctx.current_topic,
    )
    if nxt.action == "wrap":
        return Decision(rule=rule, move="WRAP", kind="closing", topic=None, topic_states=states)
    if nxt.action == "extend":
        return Decision(
            rule=rule, move="SWITCH", kind="bridge", topic=None, topic_states=states, extend=True
        )
    name = nxt.topic
    assert name is not None  # "topic" and "revisit" always name one
    revisit = nxt.action == "revisit"
    entry = next(t.entry_rung for t in ctx.agenda if t.name == name)
    ts = states[name]
    ts.rung = level.max_rung if revisit else entry
    ts.scaffolds = ts.laterals = 0
    ts.status = "active"
    ts.revisited = ts.revisited or revisit
    kind: Literal["question", "bridge"] = "question" if ctx.current_topic is None else "bridge"
    return Decision(
        rule=rule,
        move="SWITCH",
        kind=kind,
        topic=name,
        topic_states=states,
        revisit=revisit,
        budget_s=nxt.budget_s,
    )
