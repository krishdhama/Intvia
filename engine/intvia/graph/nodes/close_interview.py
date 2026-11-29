"""close_interview (template closing line, no LLM) and report_gate (TDD §3.1-3.2).

report_gate pauses after the closing turn is spoken, so engine.send can return the closing
turn at once and run generate_report on its background executor.
"""

from typing import Any

from langgraph.types import interrupt

from intvia.events import TurnRecord
from intvia.graph.deps import Deps
from intvia.graph.state import InterviewState
from intvia.records import Exchange


def close_interview(state: InterviewState, deps: Deps) -> dict[str, Any]:
    turn = TurnRecord(
        text=deps.cfg.lines.closing,
        kind="closing",
        remaining_s=max(0, deps.remaining(state)),
        done=True,
        move="WRAP",
        difficulty=state["difficulty"],
        rung=0,
    )
    exchange = Exchange(turn=turn, move="WRAP", t_question=deps.elapsed(state))
    return {
        "last_turn": turn,
        "history": [*state["history"], exchange],
        "current_topic": None,
    }


def report_gate(state: InterviewState) -> dict[str, Any]:
    interrupt("report")
    return {}
