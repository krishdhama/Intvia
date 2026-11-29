"""parse_inputs: profiles and the C12 domain check (TDD §3.2, FR-53)."""

from typing import Any

from intvia.graph.deps import Deps
from intvia.graph.prompts import data, render
from intvia.graph.state import InterviewState
from intvia.providers.base import ProviderError
from intvia.providers.llm import ask_structured
from intvia.schemas import ParsedInputs


def parse_inputs(state: InterviewState, deps: Deps) -> dict[str, Any]:
    if not state["resume_text"].strip():
        return {"error_code": "resume_unreadable"}
    msgs = render(
        "parse_inputs", resume=data("resume", state["resume_text"]), jd=data("jd", state["jd_text"])
    )
    try:
        out = ask_structured(
            deps.llm, msgs, ParsedInputs, temperature=0, node="parse_inputs", default=None
        )
    except (ValueError, ProviderError):  # invalid after a re-ask, or the provider is down
        return {"error_code": "provider_unavailable"}
    parsed = out.value
    if not parsed.domain_check.jd_is_software_role:
        return {"domain_check": parsed.domain_check, "error_code": "unsupported_role"}
    return {
        "candidate": parsed.candidate,
        "job": parsed.job,
        "domain_check": parsed.domain_check,
        "warning": None if parsed.domain_check.resume_is_software else "resume_not_software",
        "error_code": None,
    }
