"""choose_move: run the pure policy and apply its Decision to state (TDD §3.6).

Body metrics never reach the policy: an answer is passed only as an AnswerOutcome (FR-34).
"""

from typing import Any

from pydantic import TypeAdapter

from intvia.events import AnswerEvent, ControlEvent, Event, SilenceEvent
from intvia.graph.deps import Deps
from intvia.graph.nodes import open_exchange, with_open
from intvia.graph.state import InterviewState
from intvia.logic import difficulty, policy, signals
from intvia.logic.policy import AnswerOutcome, PolicyContext

EVENT: TypeAdapter[AnswerEvent | SilenceEvent | ControlEvent] = TypeAdapter(Event)


def context(
    state: InterviewState, deps: Deps, states: dict[str, Any] | None = None
) -> PolicyContext:
    return PolicyContext(
        level=state["level"],
        remaining_s=deps.remaining(state),
        current_topic=state.get("current_topic"),
        agenda=state["agenda"],
        topic_states=states if states is not None else state["topic_states"],
        extensions_done=state.get("extensions_done", 0),
    )


def closes_exchange(event: AnswerEvent | SilenceEvent | ControlEvent) -> bool:
    """Answers, the third silence, skip and end close the open question."""
    if isinstance(event, AnswerEvent):
        return True
    if isinstance(event, SilenceEvent):
        return event.phase == "pre_answer" and event.rung == 3
    return event.action != "repeat"


def choose_move(state: InterviewState, deps: Deps) -> dict[str, Any]:
    event = EVENT.validate_python(state["pending_event"])
    ex = open_exchange(state)
    elapsed = deps.elapsed(state)
    cur = state.get("current_topic")
    states = dict(state["topic_states"])
    if cur is not None and closes_exchange(event):  # time used: emission to answer end
        used = max(0.0, (ex.t_answer_end or elapsed) - ex.t_question)
        states[cur] = states[cur].model_copy(update={"time_used_s": states[cur].time_used_s + used})
    seen: AnswerOutcome | SilenceEvent | ControlEvent = event  # type: ignore[assignment]
    if isinstance(event, AnswerEvent):
        seen = AnswerOutcome(
            intent=ex.analysis.intent if ex.analysis else "answer",
            empty=not ex.transcript,
            signals=ex.signals,
        )
    decision = policy.choose_move(context(state, deps, states), seen, deps.cfg, deps.level(state))
    fields: dict[str, Any] = {}
    if not isinstance(event, AnswerEvent):
        fields["events"] = [*ex.events, event.model_dump()]
    if isinstance(event, SilenceEvent) and event.phase == "pre_answer" and event.rung < 3:
        fields["nudges"] = ex.nudges + 1
    update: dict[str, Any] = {
        "topic_states": decision.topic_states,
        "next_move": decision.move,
        "decision": decision,
    }
    if decision.no_answer:
        fields |= {"no_answer": True, "signals": signals.no_answer(), "t_answer_end": elapsed}
        diff = difficulty.update(
            difficulty.DifficultyState(
                difficulty=state["difficulty"],
                recent_p=state["recent_p"],
                since_change=state["since_change"],
            ),
            0.0,
            deps.level(state),
            deps.cfg.difficulty,
        )
        update |= diff.model_dump()
    if decision.skipped:
        fields["skipped"] = True
    if decision.silence_rung is not None:
        update["silence_rung"] = decision.silence_rung
    if not decision.extend:
        update["current_topic"] = decision.topic
    update["history"] = with_open(state, **fields)
    return update
