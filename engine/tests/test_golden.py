"""Golden set (TDD §10): 6 answers per level. Shape is checked always; the real analyzer
must land within +-1 of the expected ratings (`-m real`, ~18 LLM calls, ~500 neurons).

    uv run pytest -m real engine/tests/test_golden.py -v --no-cov
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

from intvia.config.loader import Settings
from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.graph.nodes.analyze_answer import messages
from intvia.providers import build
from intvia.providers.llm import ask_structured
from intvia.schemas import AnswerAnalysis

GOLDEN = Path(__file__).resolve().parents[2] / "samples" / "golden"
DIMS = ("correctness", "depth", "problem_solving", "ownership", "assertiveness", "specificity")


def _load(level: str) -> dict[str, Any]:
    data = yaml.safe_load((GOLDEN / f"{level}.yaml").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


ITEMS = [(lvl, a) for lvl in ("intern", "sde1", "sde2") for a in _load(lvl)["answers"]]


@pytest.mark.parametrize("level", ["intern", "sde1", "sde2"])
def test_golden_files_are_complete(level: str) -> None:
    data = _load(level)
    assert data["level"] == level and data["status"] == "owner to review"
    answers = data["answers"]
    assert len(answers) == 6 and len({a["id"] for a in answers}) == 6
    for a in answers:
        exp = a["expected"]
        assert set(exp) == set(DIMS), a["id"]
        assert (exp["ownership"] is None) == (not a["resume_topic"]), a["id"]
        assert all(v is None or 1 <= v <= 5 for v in exp.values()), a["id"]
        assert 3 <= len(a["key_points"]) <= 5 and a["transcript"].strip()


def actual(analysis: AnswerAnalysis) -> dict[str, int | None]:
    r = analysis.ratings
    return {
        "correctness": r.correctness,
        "depth": r.depth,
        "problem_solving": r.problem_solving,
        "ownership": r.ownership,
        "assertiveness": analysis.assertiveness,
        "specificity": analysis.specificity,
    }


@pytest.mark.real
@pytest.mark.parametrize(("level", "item"), ITEMS, ids=[a["id"] for _, a in ITEMS])
def test_real_analyzer_within_one(
    level: str, item: dict[str, Any], policy: PolicyConfig, levels: LevelsConfig
) -> None:
    settings = Settings()
    if not (settings.cf_account_id and settings.cf_api_token):
        pytest.skip("CF_ACCOUNT_ID / CF_API_TOKEN not set")
    msgs = messages(
        levels.levels[level],  # type: ignore[index]
        item["topic"],
        item["resume_topic"],
        item["rung"],
        item["question"],
        item["key_points"],
        item["transcript"],
        [],
    )
    llm = build(settings, policy).llm
    got = actual(
        ask_structured(llm, msgs, AnswerAnalysis, temperature=0, node="golden", default=None).value
    )
    expected = item["expected"]
    off = {
        d: (got[d], expected[d])
        for d in DIMS
        if expected[d] is not None and (got[d] is None or abs(got[d] - expected[d]) > 1)
    }
    assert not off, f"{item['id']}: (actual, expected) outside +-1: {off}"
