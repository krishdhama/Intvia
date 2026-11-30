"""transcribe: pass-through. STT already ran in engine.send (C5); typed text is used as is."""

from typing import Any

from intvia.events import AnswerEvent
from intvia.graph.deps import Deps
from intvia.graph.nodes import with_open
from intvia.graph.state import InterviewState


def transcribe(state: InterviewState, deps: Deps) -> dict[str, Any]:
    event = AnswerEvent.model_validate(state["pending_event"])
    fallback = bool(event.stt_meta and event.stt_meta.stt_fallback)
    return {
        "history": with_open(
            state,
            transcript=(event.text or "").strip(),
            body_metrics=event.body_metrics,  # stored for the report only (FR-34)
            t_answer_end=deps.elapsed(state),
        ),
        "stt_fallback": state.get("stt_fallback", False) or fallback,
    }
