"""extend_agenda: add 2-3 topics when the agenda runs low with time left (TDD §3.2, C1)."""

from typing import Any

from intvia.graph.deps import Deps
from intvia.graph.nodes import dump
from intvia.graph.nodes.choose_move import context
from intvia.graph.prompts import data, render
from intvia.graph.state import InterviewState
from intvia.logic import policy
from intvia.logic.agenda import extension_topics
from intvia.providers.base import ProviderError
from intvia.providers.llm import ask_structured
from intvia.records import AgendaDraft
from intvia.schemas import TopicState


def extend_agenda(state: InterviewState, deps: Deps) -> dict[str, Any]:
    level = deps.level(state)
    keys = list(deps.levels.anchors)
    existing = [t.name for t in state["agenda"]]
    available = deps.remaining(state) - deps.cfg.interview.wrap_remaining_s
    msgs = render(
        "extend_agenda",
        level_label=level.label,
        level_focus=level.focus,
        existing=", ".join(existing),
        anchor_keys=", ".join(keys),
        available_s=str(available),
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
            node="extend_agenda",
            default=AgendaDraft(topics=[]),
        )
        drafts = out.value.topics
    except ProviderError:
        drafts = []
    added = extension_topics(drafts, existing, keys, level, available, deps.cfg)
    agenda = [*state["agenda"], *added]
    states = {**state["topic_states"], **{t.name: TopicState(rung=t.entry_rung) for t in added}}
    grown: InterviewState = {
        **state,
        "agenda": agenda,
        "topic_states": states,
        "extensions_done": state.get("extensions_done", 0) + 1,
    }
    # Nothing valid added -> switch_topic falls through to the stretch revisit or WRAP (C1).
    decision = policy.switch_topic(context(grown, deps), deps.cfg, level)
    return {
        "agenda": agenda,
        "topic_states": decision.topic_states,
        "extensions_done": grown["extensions_done"],
        "decision": decision,
        "next_move": decision.move,
        "current_topic": decision.topic,
    }
