"""Difficulty controller: mean P of the last answers, with a cooldown (TDD §3.5, v1.1 C2)."""

from statistics import fmean

from pydantic import BaseModel

from intvia.config.models import DifficultyCfg, LevelProfile


class DifficultyState(BaseModel):
    difficulty: int
    recent_p: list[float] = []  # P of scored answers incl. no-answers, last `window` only
    since_change: int = 0  # scored answers since the last difficulty change


def initial(level: LevelProfile) -> DifficultyState:
    """Start in the middle of the level's band (intern 2, sde1 3, sde2 4)."""
    return DifficultyState(difficulty=level.band_middle)


def update(
    state: DifficultyState, p: float, level: LevelProfile, cfg: DifficultyCfg
) -> DifficultyState:
    """Feed one scored answer's P. Never takes body metrics (FR-34)."""
    recent = [*state.recent_p, p][-cfg.window :]
    since = state.since_change + 1
    difficulty = state.difficulty
    if len(recent) >= cfg.window and since >= cfg.cooldown_answers:
        mean_p = round(fmean(recent), 9)  # float sums must not flip a boundary (A-12)
        if mean_p > cfg.raise_above_mean_p:
            difficulty, since = difficulty + 1, 0
        elif mean_p < cfg.lower_below_mean_p:
            difficulty, since = difficulty - 1, 0
    lo, hi = level.band
    return DifficultyState(
        difficulty=min(hi, max(lo, difficulty)), recent_p=recent, since_change=since
    )
