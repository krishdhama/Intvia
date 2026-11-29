"""open_interview: the template greeting; no LLM. The clock starts later, at begin() (C11)."""

from typing import Any

from intvia.events import TurnRecord
from intvia.graph.deps import Deps
from intvia.graph.state import InterviewState
from intvia.records import Exchange


def open_interview(state: InterviewState, deps: Deps) -> dict[str, Any]:
    turn = TurnRecord(
        text=deps.cfg.lines.greeting,
        kind="greeting",
        remaining_s=deps.cfg.interview.duration_s,
        difficulty=state["difficulty"],
        rung=0,
    )
    return {
        "last_turn": turn,
        "history": [Exchange(turn=turn, t_question=0)],
        "current_topic": None,
        "extensions_done": 0,
        "silence_rung": 0,
        "asked_concepts": [],
        "running_summary": "",
        "started_at": None,
        "next_move": None,
        "decision": None,
        "stt_fallback": False,
        "report": None,
        "ended_early": False,
    }
