"""build_agenda: 6-10 topics, validated and budget-fitted in code (TDD §3.2, §3.7)."""

from typing import Any

from intvia.graph.deps import Deps
from intvia.graph.nodes import dump
from intvia.graph.prompts import data, render
from intvia.graph.state import InterviewState
from intvia.logic import difficulty, timing
from intvia.logic.agenda import agenda_errors, fit_budgets
from intvia.providers.base import ProviderError
from intvia.providers.llm import ask_structured
from intvia.records import AgendaDraft
from intvia.schemas import TopicState


def build_agenda(state: InterviewState, deps: Deps) -> dict[str, Any]:
    level = deps.level(state)
    keys = list(deps.levels.anchors)
    fallback = AgendaDraft(
        topics=timing.default_agenda(state["fit"], state["candidate"], keys, level, deps.cfg)
    )
    msgs = render(
        "build_agenda",
        level_label=level.label,
        level_focus=level.focus,
        max_rung=str(level.max_rung),
        resume_pct=str(round(100 * level.split["resume"])),
        concepts_pct=str(round(100 * level.split["concepts"])),
        anchor_keys=", ".join(keys),
        candidate=data("candidate_profile", dump(state["candidate"])),
        job=data("job_profile", dump(state["job"])),
        fit=data("fit", dump(state["fit"])),
    )
    try:
        out = ask_structured(
            deps.llm,
            msgs,
            AgendaDraft,
            temperature=0,
            node="build_agenda",
            default=fallback,
            reasks=0,  # On an invalid plan use the existing fit-based agenda immediately.
            check=lambda d: agenda_errors(d.topics, keys, level),
        )
        draft = out.value
    except ProviderError:
        draft = fallback
    agenda = sorted(fit_budgets(draft.topics, level, deps.cfg), key=lambda t: t.priority)
    start = difficulty.initial(level)
    return {
        "agenda": agenda,
        "topic_states": {t.name: TopicState(rung=t.entry_rung) for t in agenda},
        "difficulty": start.difficulty,
        "recent_p": start.recent_p,
        "since_change": start.since_change,
    }
