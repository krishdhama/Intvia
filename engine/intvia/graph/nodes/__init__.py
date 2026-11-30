"""One file per node (TDD §3.2). Nodes only orchestrate: every decision is in logic/."""

import json
from functools import cache
from importlib.resources import files
from typing import Any

from pydantic import BaseModel

from intvia.graph.state import InterviewState
from intvia.records import Exchange


def open_exchange(state: InterviewState) -> Exchange:
    return state["history"][-1]


def with_open(state: InterviewState, **fields: Any) -> list[Exchange]:
    """A new history list whose last exchange has `fields` updated (state is never mutated)."""
    history = list(state["history"])
    history[-1] = history[-1].model_copy(update=fields)
    return history


def dump(model: BaseModel | list[Any] | dict[str, Any]) -> str:
    """Compact JSON for prompt data blocks."""
    if isinstance(model, BaseModel):
        return model.model_dump_json(exclude_none=True)
    return json.dumps(
        [m.model_dump(exclude_none=True) if isinstance(m, BaseModel) else m for m in model]
        if isinstance(model, list)
        else model
    )


@cache
def move_instructions() -> dict[str, str]:
    """`v1_moves.md`: one `NAME: instruction` per line."""
    text = (files("intvia.graph.prompts") / "v1_moves.md").read_text(encoding="utf-8")
    pairs = (line.split(":", 1) for line in text.splitlines() if ":" in line)
    return {k.strip(): v.strip() for k, v in pairs}
