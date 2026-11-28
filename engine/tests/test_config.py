from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from intvia.config.loader import CONFIG_DIR, load_levels, load_policy
from intvia.config.models import LevelsConfig, PolicyConfig


def _raw(name: str) -> dict[str, Any]:
    data = yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_real_files_load(policy: PolicyConfig, levels: LevelsConfig) -> None:
    assert policy.interview.duration_s == 1800
    assert policy.interview.main_block_s == 1500
    assert policy.policy.min_scored_for_topic_switch == 2  # v1.1 C3
    assert policy.difficulty.cooldown_answers == 2  # v1.1 C2
    assert policy.agenda.max_extensions == 2  # v1.1 C1
    assert policy.quota.per_ip_daily == 1  # v1.1 C10
    assert {k: v.band_middle for k, v in levels.levels.items()} == {
        "intern": 2,
        "sde1": 3,
        "sde2": 4,
    }
    assert levels.levels["sde2"].max_rung == 4
    assert len(levels.anchors) == 15


def test_load_from_explicit_path(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text(yaml.safe_dump(_raw("policy.yaml")), encoding="utf-8")
    assert load_policy(path).version == 1
    path = tmp_path / "levels.yaml"
    path.write_text(yaml.safe_dump(_raw("levels.yaml")), encoding="utf-8")
    assert load_levels(path).version == 1


def _policy_with(path: list[str], value: object) -> dict[str, Any]:
    data = _raw("policy.yaml")
    node = data
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return data


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (["signals", "confidence_weights", "A"], 0.5, "confidence_weights must sum to 1"),
        (["signals", "k_weights", "depth"], 0.5, "k_weights must sum to 1"),
        (["signals", "performance_weights", "K"], 0.7, "performance_weights must sum to 1"),
        (["signals", "fluency", "weights", "fillers"], 0.3, "fluency.weights must sum to 1"),
        (["scoring", "dimension_weights", "ownership"], 0.2, "dimension_weights must sum to 1"),
        (["scoring", "labels", "almost"], 80, "ready must exceed almost"),
        (["difficulty", "lower_below_mean_p"], 0.8, "must exceed lower_below_mean_p"),
        (["policy", "typo_key"], 1, "Extra inputs are not permitted"),
        (["version"], 2, "Input should be 1"),
    ],
)
def test_policy_validation_rejects(path: list[str], value: object, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        PolicyConfig.model_validate(_policy_with(path, value))


def _levels_with(level: str, key: str, value: object) -> dict[str, Any]:
    data = _raw("levels.yaml")
    data["levels"][level][key] = value
    return data


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("band", [4, 2], "band must satisfy"),
        ("band", [0, 3], "band must satisfy"),
        ("band", [3, 6], "band must satisfy"),
        ("split", {"resume": 0.5, "concepts": 0.6}, "split must sum to 1"),
        ("split", {"resume": 1.0}, "split needs both"),
        ("max_rung", 5, "less than or equal to 4"),
    ],
)
def test_level_validation_rejects(key: str, value: object, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        LevelsConfig.model_validate(_levels_with("sde1", key, value))


def test_rubric_needs_all_anchors() -> None:
    data = _raw("levels.yaml")
    del data["levels"]["intern"]["rubric"]["depth"][3]
    with pytest.raises(ValidationError, match="rubric needs anchors"):
        LevelsConfig.model_validate(data)


def test_levels_need_all_three() -> None:
    data = _raw("levels.yaml")
    del data["levels"]["sde2"]
    with pytest.raises(ValidationError, match="levels must define"):
        LevelsConfig.model_validate(data)


def test_anchor_missing_a_level_is_named() -> None:
    data = _raw("levels.yaml")
    del data["anchors"]["caching"]["sde1"]
    with pytest.raises(ValidationError, match="anchors missing a level: caching"):
        LevelsConfig.model_validate(data)


ANCHOR_TOPICS = {
    "database_indexing", "caching", "rest_api_design", "concurrency", "oop", "hashing",
    "sql_joins", "os_processes_threads", "networking", "testing", "git", "message_queues",
    "authentication", "react_state", "cloud_basics",
}  # fmt: skip


def test_all_15_anchor_topics_have_every_level(levels: LevelsConfig) -> None:
    assert set(levels.anchors) == ANCHOR_TOPICS
    for topic, per_level in levels.anchors.items():
        assert set(per_level) == {"intern", "sde1", "sde2"}, topic
        assert all(q.strip().endswith("?") or q.strip().endswith(".") for q in per_level.values())


def test_every_level_has_full_rubric_anchors(levels: LevelsConfig) -> None:
    for name, profile in levels.levels.items():
        assert set(profile.rubric) == {"correctness", "depth", "problem_solving", "ownership"}, name
        assert all(set(a) == {1, 3, 5} for a in profile.rubric.values()), name


def test_v1_1_policy_blocks(policy: PolicyConfig) -> None:
    assert policy.metrics.success_p == 0.6
    assert policy.session.partial_report_min_scored == 5  # C9
    assert policy.quota.rates.stt_per_audio_min == 46.63
    assert policy.quota.min_to_start == 2500
