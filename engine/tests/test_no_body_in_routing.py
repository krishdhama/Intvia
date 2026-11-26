"""FR-34: no body-metric input can reach logic/policy.py or logic/difficulty.py.

Walks every parameter type of every public function, recursing into Pydantic models,
and checks that no body type is reachable and no input field is named like one.
Config models are walked for types but exempt from the name check: they hold thresholds
(e.g. `scoring.body_min_face_ratio`), not per-answer data.
"""

import inspect
import types
import typing
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from pydantic import BaseModel

from intvia.events import AnswerEvent
from intvia.logic import difficulty, policy
from intvia.schemas import BodyLanguage, BodyMetrics

BODY_TYPES: set[type[BaseModel]] = {BodyMetrics, BodyLanguage}


def _walk(tp: Any, seen: set[Any], path: str) -> Iterator[tuple[str, Any]]:
    """Yield (path, type) for every type reachable from `tp`."""
    if tp in seen:
        return
    seen.add(tp)
    yield path, tp
    for arg in typing.get_args(tp):
        yield from _walk(arg, seen, path)
    if isinstance(tp, type) and issubclass(tp, BaseModel):
        for name, field in tp.model_fields.items():
            yield path + "." + name, None  # field name marker
            yield from _walk(field.annotation, seen, path + "." + name)


def _public_functions(module: types.ModuleType) -> list[Callable[..., Any]]:
    return [
        fn
        for name, fn in inspect.getmembers(module, inspect.isfunction)
        if not name.startswith("_") and fn.__module__ == module.__name__
    ]


def _reachable(fn: Callable[..., Any]) -> list[tuple[str, Any]]:
    hints = typing.get_type_hints(fn)
    hints.pop("return", None)
    found: list[tuple[str, Any]] = []
    for param, tp in hints.items():
        found.extend(_walk(tp, set(), f"{fn.__name__}({param})"))
    return found


FUNCTIONS = _public_functions(policy) + _public_functions(difficulty)


def test_routing_functions_are_found() -> None:
    names = {fn.__name__ for fn in FUNCTIONS}
    assert {"choose_move", "switch_topic", "initial", "update"} <= names


@pytest.mark.parametrize("fn", FUNCTIONS, ids=lambda fn: f"{fn.__module__}.{fn.__name__}")
def test_no_body_input_reaches_routing(fn: Callable[..., Any]) -> None:
    for path, tp in _reachable(fn):
        assert tp not in BODY_TYPES, f"{path} reaches {tp}"
        if not path.startswith((f"{fn.__name__}(cfg)", f"{fn.__name__}(level)")):
            assert "body" not in path.lower(), path


def test_walker_does_see_body_metrics_on_answer_events() -> None:
    # Guards the test itself: the raw AnswerEvent carries body metrics, the policy input does not.
    reached = {tp for _, tp in _walk(AnswerEvent, set(), "AnswerEvent")}
    assert BodyMetrics in reached
