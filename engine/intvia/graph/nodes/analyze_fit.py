"""analyze_fit: strong / claimed / missing per JD skill (TDD §3.2)."""

from typing import Any

from intvia.graph.deps import Deps
from intvia.graph.nodes import dump
from intvia.graph.prompts import data, render
from intvia.graph.state import InterviewState
from intvia.providers.base import ProviderError
from intvia.providers.llm import ask_structured
from intvia.schemas import FitAnalysis, SkillFit


def string_match_fit(state: InterviewState) -> FitAnalysis:
    """Safe default: `claimed` if the resume names the skill, else `missing`."""
    resume = state["resume_text"].lower()
    return FitAnalysis(
        skills=[
            SkillFit(skill=s, status="claimed" if s.lower() in resume else "missing")
            for s in state["job"].required_skills
        ]
    )


def analyze_fit(state: InterviewState, deps: Deps) -> dict[str, Any]:
    level = deps.level(state)
    msgs = render(
        "analyze_fit",
        level_label=level.label,
        level_focus=level.focus,
        candidate=data("candidate_profile", dump(state["candidate"])),
        job=data("job_profile", dump(state["job"])),
    )
    default = string_match_fit(state)
    try:
        out = ask_structured(
            deps.llm, msgs, FitAnalysis, temperature=0, node="analyze_fit", default=default
        )
    except ProviderError:
        return {"fit": default}
    return {"fit": out.value}
