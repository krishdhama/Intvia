"""speak: voice the line and its rephrase into turn_audio; attach the silence plan (TDD §3.2).

Fixed lines use pre-voiced clips (`clip:<name>`). NUDGE, REPEAT and backchannel turns are
already voiced or silent, so they make no TTS call (NFR-03). TTS failure -> audio_ref None.
"""

from typing import Any

from intvia.audio_store import AudioKind
from intvia.clips import clip_ref
from intvia.graph.deps import Deps
from intvia.graph.nodes import with_open
from intvia.graph.state import InterviewState
from intvia.logic.silence import build_plan
from intvia.providers.base import ProviderError

PLANNED_KINDS = frozenset({"greeting", "question", "follow_up", "bridge"})


def _voice(deps: Deps, state: InterviewState, text: str, ref: str, kind: AudioKind) -> str | None:
    fixed = clip_ref(text, deps.cfg.lines)
    if fixed is not None:
        return fixed
    try:
        mp3 = deps.tts.synthesize(text, node="speak")
    except ProviderError:
        return None  # the client speaks the text with speechSynthesis (FR-47)
    deps.audio.put(state["session_id"], ref, kind, mp3)
    return ref


def speak(state: InterviewState, deps: Deps) -> dict[str, Any]:
    turn = state["last_turn"]
    if state.get("next_move") in ("NUDGE", "REPEAT") or turn.kind == "backchannel":
        return {}
    n = len(state["history"])
    update: dict[str, Any] = {"audio_ref": _voice(deps, state, turn.text, f"t{n}", "question")}
    if turn.kind in PLANNED_KINDS:
        rephrase = turn.rephrase or turn.text
        update["silence_plan"] = build_plan(state["difficulty"], rephrase, deps.cfg)
        update["rephrase_audio_ref"] = (
            update["audio_ref"]
            if rephrase == turn.text
            else _voice(deps, state, rephrase, f"t{n}r", "rephrase")
        )
    voiced = turn.model_copy(update=update)
    # Every turn that reaches here opened a new exchange (write_turn / open / close).
    return {"last_turn": voiced, "history": with_open(state, turn=voiced)}
