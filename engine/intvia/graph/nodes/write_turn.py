"""write_turn: the next interviewer line (TDD §3.2, §3.10). No LLM for NUDGE, REPEAT, records."""

from string import Template
from typing import Any, Literal

from intvia.events import TurnRecord
from intvia.graph.deps import Deps
from intvia.graph.nodes import move_instructions, open_exchange
from intvia.graph.prompts import data, render
from intvia.graph.state import InterviewState
from intvia.logic.silence import nudge_line
from intvia.logic.validate import HOOK_MOVES, turn_errors
from intvia.providers.base import ProviderError
from intvia.providers.llm import ask_structured
from intvia.records import Exchange, WrittenTurn


def _fallback(state: InterviewState, deps: Deps, topic: str, bridge: bool) -> WrittenTurn:
    """The level's calibration anchor for the topic, else a template line (TDD §3.2)."""
    t = next(t for t in state["agenda"] if t.name == topic)
    anchor = deps.levels.anchors.get(t.anchor_key or "", {}).get(state["level"])
    lines = deps.cfg.lines
    text = anchor or (
        Template(lines.fallback_switch).safe_substitute(topic=topic.replace("_", " "))
        if bridge
        else lines.fallback_lateral
    )
    return WrittenTurn(
        text=text,
        rephrase=text,
        key_points=["(fallback)"] * 3,
        concept=f"{topic} (fallback {len(state['history'])})",
        rung=state["topic_states"][topic].rung,
        difficulty=state["difficulty"],
    )


def _summary(state: InterviewState, deps: Deps) -> str:
    """Code-built running summary of answers older than the prompt's context window."""
    older = state["history"][: -deps.cfg.llm.context_last_exchanges]
    return " | ".join(e.analysis.answer_summary for e in older if e.analysis)[-600:]


def write_turn(state: InterviewState, deps: Deps) -> dict[str, Any]:
    decision = state["decision"]
    assert decision is not None  # choose_move or extend_agenda always sets it
    ex = open_exchange(state)
    remaining = deps.remaining(state)
    if decision.move is None:  # row R: record only, silent backchannel turn
        turn = ex.turn.model_copy(
            update={"text": "", "kind": "backchannel", "audio_ref": None, "silence_plan": None}
        )
        return {"last_turn": turn.model_copy(update={"remaining_s": remaining})}
    if decision.move == "REPEAT":
        return {"last_turn": ex.turn.model_copy(update={"remaining_s": remaining})}
    if decision.move == "NUDGE":
        nudge_rung: Literal[1, 2] = 1 if decision.silence_rung == 1 else 2
        plan = ex.turn.silence_plan
        text = nudge_line(plan, nudge_rung) if plan else deps.cfg.lines.nudge1
        ref = "clip:nudge1" if nudge_rung == 1 else ex.turn.rephrase_audio_ref
        nudge = ex.turn.model_copy(
            update={"text": text, "kind": "nudge", "audio_ref": ref, "silence_plan": None}
        )
        return {"last_turn": nudge.model_copy(update={"remaining_s": remaining})}

    topic = decision.topic or state["current_topic"]
    assert topic is not None  # every non-WRAP move has a topic
    move = decision.move
    bridge = move == "SWITCH"
    level = deps.level(state)
    t = next(t for t in state["agenda"] if t.name == topic)
    rung = state["topic_states"][topic].rung
    transcript = ex.transcript or ""
    needs_hook = move in HOOK_MOVES
    instr = move_instructions()
    msgs = render(
        "write_turn",
        max_words=str(deps.cfg.llm.max_question_words),
        max_sentences=str(deps.cfg.llm.max_question_sentences),
        hook_rule=instr["HOOK"] if needs_hook else instr["NO_HOOK"],
        asked_concepts=", ".join(state.get("asked_concepts", [])) or "none",
        rung=str(rung),
        rung_label=deps.levels.rungs.get(rung, ""),  # type: ignore[call-overload]
        difficulty=str(state["difficulty"]),
        level_label=level.label,
        move=move,
        move_instruction=instr["REVISIT" if decision.revisit else move],
        anchor=deps.levels.anchors.get(t.anchor_key or "", {}).get(state["level"], "none"),
        topic=topic,
        summary=data("summary", state.get("running_summary", "") or "none"),
        transcript=data("transcript", transcript or "(no answer)"),
    )
    default = _fallback(state, deps, topic, bridge)
    asked = state.get("asked_concepts", [])
    try:
        out = ask_structured(
            deps.llm,
            msgs,
            WrittenTurn,
            temperature=deps.cfg.llm.temperature_write,
            node="write_turn",
            default=default,
            check=lambda w: turn_errors(
                w.text, w.key_points, w.concept, w.hook, move, transcript, asked, deps.cfg
            ),
        )
        written = out.value
    except ProviderError:
        written = default
    kind = decision.kind or "follow_up"
    turn = TurnRecord(
        text=written.text,
        kind=kind,
        remaining_s=remaining,
        move=move,
        topic=topic,
        concept=written.concept,
        hook=written.hook if needs_hook else None,
        key_points=[] if written is default else written.key_points,
        rephrase=written.rephrase,
        difficulty=state["difficulty"],
        rung=rung,
    )
    history = [*state["history"], Exchange(turn=turn, move=move, t_question=deps.elapsed(state))]
    update: dict[str, Any] = {
        "last_turn": turn,
        "history": history,
        "asked_concepts": [*asked, written.concept],
        "silence_rung": 0,
    }
    if len(history) % deps.cfg.llm.summary_every == 0:
        update["running_summary"] = _summary(state, deps)
    return update
