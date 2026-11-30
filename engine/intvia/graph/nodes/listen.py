"""listen and route_event (TDD §3.2): wait for the next event, then branch on its type."""

from typing import Any, Literal

from langgraph.types import interrupt

from intvia.graph.state import InterviewState


def listen(state: InterviewState) -> dict[str, Any]:
    """Pause until engine.send resumes with Command(resume=event_dict)."""
    event = interrupt("listen")
    return {"pending_event": event}


def route_event(state: InterviewState) -> Literal["transcribe", "choose_move"]:
    event = state.get("pending_event") or {}
    if event.get("type") == "answer":
        return "transcribe"
    if event.get("type") in ("silence", "control"):
        return "choose_move"
    raise ValueError(f"InvalidEvent: {event.get('type')!r}")  # engine.send validates first
