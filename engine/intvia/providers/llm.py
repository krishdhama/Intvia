"""LLM provider protocol and the structured-output helper (TDD §3.10, §3.11)."""

import logging
import re
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypedDict

from pydantic import BaseModel, ValidationError

log = logging.getLogger("intvia.llm")


class Message(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMReply:
    text: str
    in_tokens: int
    out_tokens: int


class LLMProvider(Protocol):
    def chat(
        self,
        messages: list[Message],
        *,
        temperature: float,
        json_schema: dict[str, Any] | None,
        node: str,
    ) -> LLMReply: ...


_THINK = re.compile(r"<think>.*?</think>", flags=re.DOTALL)
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def extract_json(text: str) -> str:
    """Strip Qwen3 <think> blocks and markdown fences; keep the outermost JSON object."""
    text = _FENCE.sub("", _THINK.sub("", text).strip()).strip()
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if 0 <= start < end else text


class Check(Protocol):
    def __call__(self, value: Any, /) -> list[str]: ...


def no_check(_: Any) -> list[str]:
    return []


@dataclass(frozen=True)
class Structured[T: BaseModel]:
    value: T
    used_default: bool


def ask_structured[T: BaseModel](
    llm: LLMProvider,
    messages: list[Message],
    model: type[T],
    *,
    temperature: float,
    node: str,
    default: T | None,
    check: Check = no_check,
    reasks: int = 1,
) -> Structured[T]:
    """Call the LLM for `model`; on invalid output re-ask with the error, then fall back.

    `check` adds code-level guardrails (hook, word limits...). With `default=None` the last
    error is raised as ValueError (setup nodes fail instead of guessing).
    """
    schema = model.model_json_schema()
    convo = list(messages)
    error = ""
    for _ in range(reasks + 1):
        reply = llm.chat(convo, temperature=temperature, json_schema=schema, node=node)
        try:
            value = model.model_validate_json(extract_json(reply.text))
            problems = check(value)
        except ValidationError as exc:  # also raised for text that is not JSON
            problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()]
        if not problems:
            return Structured(value, used_default=False)
        error = "; ".join(problems)
        convo = [
            *messages,
            {"role": "assistant", "content": reply.text},
            {
                "role": "user",
                "content": f"Your output was invalid: {error}. Reply again with only valid JSON.",
            },
        ]
    log.warning("llm_default_used", extra={"node": node, "error_count": error.count(";") + 1})
    if default is None:
        raise ValueError(f"{node}: invalid LLM output after re-ask: {error}")
    return Structured(default, used_default=True)
