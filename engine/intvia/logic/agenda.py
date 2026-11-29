"""Agenda checks for LLM output and budget fitting (TDD §3.2, §3.7, §3.10; C1)."""

from collections.abc import Sequence
from typing import Literal

from intvia.config.models import LevelProfile, PolicyConfig
from intvia.schemas import Source, Topic

MIN_TOPICS, MAX_TOPICS = 6, 10
SOURCE_RANK: dict[Source, int] = {"both": 0, "jd": 1, "resume": 2}
Section = Literal["resume", "concepts"]
PAIRS: tuple[tuple[Section, Section], ...] = (("resume", "concepts"), ("concepts", "resume"))


def section_of(source: Source) -> Section:
    return "concepts" if source == "jd" else "resume"


def agenda_errors(
    topics: list[Topic], anchor_keys: Sequence[str], level: LevelProfile
) -> list[str]:
    """Structural rules build_agenda must meet; budgets are fitted in code afterwards."""
    errors = []
    if not MIN_TOPICS <= len(topics) <= MAX_TOPICS:
        errors.append(f"agenda needs {MIN_TOPICS}-{MAX_TOPICS} topics, got {len(topics)}")
    names = [t.name for t in topics]
    if len(set(names)) != len(names):
        errors.append("topic names must be unique")
    bad = [
        t.anchor_key for t in topics if t.anchor_key is not None and t.anchor_key not in anchor_keys
    ]
    if bad:
        errors.append(f"anchor_key must be one of the given keys or null, got {', '.join(bad)}")
    if any(t.entry_rung > level.max_rung for t in topics):
        errors.append(f"entry_rung must be at most {level.max_rung}")
    if any(t.source == "jd" and t.entry_rung != 1 for t in topics):
        errors.append("JD-only topics start at entry_rung 1")
    ordered = sorted(topics, key=lambda t: t.priority)
    ranks = [SOURCE_RANK[t.source] for t in ordered]
    if ranks != sorted(ranks):
        errors.append("priority order must be both, then jd, then resume")
    if len({t.priority for t in topics}) != len(topics):
        errors.append("priorities must be unique")
    return errors


def scale(weights: list[int], total: int) -> list[int]:
    """Integers proportional to `weights` that sum to exactly `total`; remainder to the first."""
    w = [max(1, x) for x in weights]
    parts = [x * total // sum(w) for x in w]
    parts[0] += total - sum(parts)
    return parts


def fit_budgets(topics: list[Topic], level: LevelProfile, cfg: PolicyConfig) -> list[Topic]:
    """Rescale budgets so each section sums to split x main block (TDD §3.7). A section with
    no topics gives its time to the other one."""
    main = cfg.interview.main_block_s
    sections = [section_of(t.source) for t in topics]
    budgets = [t.budget_s for t in topics]
    for sec, other in PAIRS:
        idxs = [i for i, s in enumerate(sections) if s == sec]
        if not idxs:
            continue
        share = level.split[sec] + (0 if other in sections else level.split[other])
        fitted = scale([topics[i].budget_s for i in idxs], round(share * main))
        for i, b in zip(idxs, fitted, strict=True):
            budgets[i] = b
    return [t.model_copy(update={"budget_s": b}) for t, b in zip(topics, budgets, strict=True)]


def extension_topics(
    drafts: list[Topic],
    existing: Sequence[str],
    anchor_keys: Sequence[str],
    level: LevelProfile,
    available_s: int,
    cfg: PolicyConfig,
) -> list[Topic]:
    """Keep valid new topics (C1): no duplicates, anchor key from the list or null, entry rung
    min(2, max_rung), priorities after the agenda, budgets shrunk to fit the time left."""
    seen = {n.lower() for n in existing}
    keep: list[Topic] = []
    for t in drafts:
        if t.name.lower() in seen or len(keep) >= cfg.agenda.extension_topics:
            continue
        seen.add(t.name.lower())
        keep.append(t)
    if not keep or available_s <= 0:
        return []
    budgets = [t.budget_s for t in keep]
    if sum(budgets) > available_s:
        budgets = scale(budgets, available_s)
    entry = min(2, level.max_rung)
    return [
        t.model_copy(
            update={
                "anchor_key": t.anchor_key if t.anchor_key in anchor_keys else None,
                "entry_rung": entry,
                "priority": len(existing) + i + 1,
                "budget_s": b,
            }
        )
        for i, (t, b) in enumerate(zip(keep, budgets, strict=True))
    ]
