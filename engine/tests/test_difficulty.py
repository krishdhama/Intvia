import pytest

from intvia.config.models import LevelName, LevelsConfig, PolicyConfig
from intvia.logic import difficulty
from intvia.logic.difficulty import DifficultyState


def _feed(
    state: DifficultyState,
    ps: list[float],
    level: LevelName,
    levels: LevelsConfig,
    policy: PolicyConfig,
) -> DifficultyState:
    for p in ps:
        state = difficulty.update(state, p, levels.levels[level], policy.difficulty)
    return state


@pytest.mark.parametrize(("level", "start"), [("intern", 2), ("sde1", 3), ("sde2", 4)])
def test_starts_mid_band(levels: LevelsConfig, level: LevelName, start: int) -> None:
    state = difficulty.initial(levels.levels[level])
    assert (state.difficulty, state.recent_p, state.since_change) == (start, [], 0)


def test_needs_a_full_window(levels: LevelsConfig, policy: PolicyConfig) -> None:
    state = _feed(DifficultyState(difficulty=3), [0.9, 0.9, 0.9], "sde1", levels, policy)
    assert (state.difficulty, state.since_change) == (3, 3)


def test_raises_above_070(levels: LevelsConfig, policy: PolicyConfig) -> None:
    state = _feed(DifficultyState(difficulty=3), [0.9] * 4, "sde1", levels, policy)
    assert (state.difficulty, state.since_change) == (4, 0)


def test_lowers_below_055(levels: LevelsConfig, policy: PolicyConfig) -> None:
    state = _feed(DifficultyState(difficulty=3), [0.3] * 4, "sde1", levels, policy)
    assert (state.difficulty, state.since_change) == (2, 0)


@pytest.mark.parametrize("p", [0.55, 0.6, 0.7])
def test_holds_inside_target_band(levels: LevelsConfig, policy: PolicyConfig, p: float) -> None:
    # A mean of exactly 0.70 is not "> 0.70"; exactly 0.55 is not "< 0.55" (A-12 rounding).
    state = _feed(DifficultyState(difficulty=3), [p] * 4, "sde1", levels, policy)
    assert (state.difficulty, state.since_change) == (3, 4)


def test_cooldown_allows_one_change_per_two_answers(
    levels: LevelsConfig, policy: PolicyConfig
) -> None:
    state = _feed(DifficultyState(difficulty=3), [0.9] * 4, "sde2", levels, policy)
    assert state.difficulty == 4
    state = _feed(state, [0.9], "sde2", levels, policy)
    assert (state.difficulty, state.since_change) == (4, 1)  # blocked by the cooldown
    state = _feed(state, [0.9], "sde2", levels, policy)
    assert (state.difficulty, state.since_change) == (5, 0)


def test_clamps_at_band_top(levels: LevelsConfig, policy: PolicyConfig) -> None:
    state = _feed(DifficultyState(difficulty=4), [0.95] * 4, "sde1", levels, policy)
    assert (state.difficulty, state.since_change) == (4, 0)


def test_clamps_at_band_bottom(levels: LevelsConfig, policy: PolicyConfig) -> None:
    state = _feed(DifficultyState(difficulty=1), [0.0] * 4, "intern", levels, policy)
    assert state.difficulty == 1


def test_no_answers_count_as_zero(levels: LevelsConfig, policy: PolicyConfig) -> None:
    # mean(0.8, 0.8, 0.0, 0.0) = 0.4 < 0.55 -> lower
    state = _feed(DifficultyState(difficulty=3), [0.8, 0.8, 0.0, 0.0], "sde1", levels, policy)
    assert state.difficulty == 2


def test_window_keeps_last_four(levels: LevelsConfig, policy: PolicyConfig) -> None:
    # 4th answer: mean(0.1, 0.6, 0.6, 0.6) = 0.475 -> lower to 2.
    # 5th answer: window (0.6 x4) = 0.6, but the cooldown (since_change = 1) blocks a change.
    ps = [0.1, 0.6, 0.6, 0.6, 0.6]
    state = _feed(DifficultyState(difficulty=3), ps, "sde1", levels, policy)
    assert state.recent_p == [0.6] * 4
    assert (state.difficulty, state.since_change) == (2, 1)
