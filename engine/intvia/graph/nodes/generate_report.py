"""generate_report: numbers in code (logic/report.py), words from one LLM call (TDD §3.12)."""

from typing import Any

from intvia.graph.deps import Deps
from intvia.graph.nodes import dump
from intvia.graph.prompts import data, render
from intvia.graph.state import InterviewState
from intvia.logic import report
from intvia.logic.validate import quote_ok
from intvia.providers.base import ProviderError
from intvia.providers.llm import ask_structured
from intvia.records import ReportNarrative


def narrative_errors(n: ReportNarrative, transcript: str) -> list[str]:
    quotes = [p.quote for p in (*n.strengths, *n.improvements)]
    bad = sum(not quote_ok(q, transcript) for q in quotes)
    return [f"{bad} quote(s) are not verbatim from the transcript"] if bad else []


def generate_report(state: InterviewState, deps: Deps) -> dict[str, Any]:
    level = deps.level(state)
    history = state["history"]
    started = state.get("started_at")
    numbers = report.build(
        role=state["job"].title,
        level_name=state["level"],
        level=level,
        date=(started or deps.clock()).date().isoformat(),
        duration_s=round(deps.elapsed(state)),
        agenda=state["agenda"],
        states=state["topic_states"],
        history=history,
        required_skills=state["job"].required_skills,
        narrative=None,
        ended_early=state.get("ended_early", False),
        cfg=deps.cfg,
    )
    transcript = "\n".join(e.transcript for e in history if e.transcript)
    evidence = [
        {"question": e.turn.text, "summary": e.analysis.answer_summary, "gaps": e.analysis.gaps}
        for e in history
        if e.analysis and e.scored
    ]
    msgs = render(
        "generate_report",
        level_label=level.label,
        scores=data("scores", dump([*numbers.dimensions, numbers.header])),
        topic_map=data("topic_map", dump(numbers.topic_map)),
        evidence=data("evidence", dump(evidence)),
        fit=data("fit", dump(state["fit"])),
    )
    try:
        out = ask_structured(
            deps.llm,
            msgs,
            ReportNarrative,
            temperature=0,
            node="generate_report",
            default=None,
            check=lambda n: narrative_errors(n, transcript),
        )
        narrative: ReportNarrative | None = out.value
    except (ValueError, ProviderError):
        narrative = None  # numbers only, "Narrative unavailable"
    return {"report": numbers if narrative is None else report.with_narrative(numbers, narrative)}
