"""score_signals: K A F L S C P, the topic EMA and the difficulty controller. Pure code."""

from typing import Any

from intvia.events import AnswerEvent
from intvia.graph.deps import Deps
from intvia.graph.nodes import open_exchange, with_open
from intvia.graph.state import InterviewState
from intvia.logic import difficulty, signals
from intvia.logic.policy import NOT_SCORED


def score_signals(state: InterviewState, deps: Deps) -> dict[str, Any]:
    ex = open_exchange(state)
    analysis = ex.analysis
    cur = state.get("current_topic")
    if analysis is None or analysis.intent in NOT_SCORED or cur is None:
        return {"history": with_open(state, scored=False)}  # warm-up, clarification, meta
    event = AnswerEvent.model_validate(state["pending_event"])
    plan = ex.turn.silence_plan
    think = plan.think_time_s if plan else deps.cfg.silence.think_max_s
    sig = signals.compute(
        analysis,
        len(ex.turn.key_points),
        event.timeline,
        ex.transcript or "",
        think,
        ex.nudges,
        deps.cfg,
    )
    states = dict(state["topic_states"])
    states[cur] = signals.record_scored(states[cur], sig.P, deps.cfg.signals.topic_ema_alpha)
    diff = difficulty.update(
        difficulty.DifficultyState(
            difficulty=state["difficulty"],
            recent_p=state["recent_p"],
            since_change=state["since_change"],
        ),
        sig.P,
        deps.level(state),
        deps.cfg.difficulty,
    )
    return {
        "history": with_open(state, signals=sig, scored=True),
        "topic_states": states,
        "difficulty": diff.difficulty,
        "recent_p": diff.recent_p,
        "since_change": diff.since_change,
    }
