"""Clock, phases and next-topic selection (TDD §3.7, v1.1 C1/C11)."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from intvia.config.models import InterviewCfg, LevelProfile, PolicyConfig
from intvia.schemas import CandidateProfile, FitAnalysis, Source, Topic, TopicState

Phase = Literal["warmup", "main", "wrap", "overrun", "over"]
Section = Literal["resume", "concepts"]


def elapsed_s(started_at: datetime | None, now: datetime) -> float:
    """Seconds since engine.begin(); 0 before it (prep time never counts)."""
    return 0.0 if started_at is None else (now - started_at).total_seconds()


def remaining_s(started_at: datetime | None, now: datetime, cfg: InterviewCfg) -> int:
    return int(cfg.duration_s - elapsed_s(started_at, now))


def phase(started_at: datetime | None, now: datetime, cfg: InterviewCfg) -> Phase:
    elapsed = elapsed_s(started_at, now)
    left = cfg.duration_s - elapsed
    if elapsed < cfg.warmup_end_s:
        return "warmup"
    if left > cfg.wrap_remaining_s:
        return "main"
    if left > 0:
        return "wrap"
    if left > -cfg.overrun_max_s:
        return "overrun"  # a running answer may finish until 32:00
    return "over"


class NextTopic(BaseModel):
    action: Literal["topic", "extend", "revisit", "wrap"]
    topic: str | None = None
    budget_s: int | None = None  # set only when no topic fits: trimmed to the time left


def section(topic: Topic) -> Section:
    """Resume section = sources resume/both; concept section = JD-only topics."""
    return "concepts" if topic.source == "jd" else "resume"


def next_topic(
    agenda: list[Topic],
    states: dict[str, TopicState],
    remaining: int,
    extensions_done: int,
    split: dict[Section, float],
    cfg: PolicyConfig,
    *,
    allow_extend: bool = True,
) -> NextTopic:
    """Pick what follows a SWITCH: a topic, an agenda extension, a stretch revisit or WRAP.

    `allow_extend=False` is used for the re-run after `extend_agenda`, so one extension
    that leaves <= 2 topics pending cannot trigger another at once (A-3).
    """
    ag = cfg.agenda
    available = remaining - cfg.interview.wrap_remaining_s
    if available <= 0:
        return NextTopic(action="wrap")  # A-6
    order = {t.name: i for i, t in enumerate(agenda)}
    candidates = [t for t in agenda if states[t.name].status == "pending"]
    if (
        allow_extend
        and len(candidates) <= ag.extend_when_pending_le
        and available >= ag.extend_min_remaining_s
        and extensions_done < ag.max_extensions
    ):
        return NextTopic(action="extend")
    if not candidates:
        revisits = [
            t
            for t in agenda
            if states[t.name].status == "mastered" and not states[t.name].revisited
        ]
        if ag.stretch_revisit and revisits:
            best = min(revisits, key=lambda t: (t.priority, order[t.name]))
            return NextTopic(action="revisit", topic=best.name)
        return NextTopic(action="wrap")
    fit = [t for t in candidates if t.budget_s <= available]
    main_block = cfg.interview.main_block_s
    deficit = {
        s: split[s] * main_block
        - sum(states[t.name].time_used_s for t in agenda if section(t) == s)
        for s in ("resume", "concepts")
    }
    best = min(
        fit or candidates,
        key=lambda t: (-deficit[section(t)], t.priority, order[t.name]),  # A-7
    )
    return NextTopic(action="topic", topic=best.name, budget_s=None if fit else available)


# Default agenda (A-11 moved here from P2): per-group caps keep a mix within 6-10 topics.
GROUP_CAPS: dict[Source, int] = {"both": 4, "jd": 4, "resume": 2}
MIN_TOPICS = 6


def slug(text: str) -> str:
    """'Database Indexing' -> 'database_indexing'."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def default_agenda(
    fit: FitAnalysis,
    candidate: CandidateProfile,
    anchor_keys: list[str],
    level: LevelProfile,
    cfg: PolicyConfig,
) -> list[Topic]:
    """Deterministic agenda when build_agenda's LLM output is unusable (TDD §3.2).

    Order both -> JD-only -> resume-only (fit order inside each), padded with unused anchor
    topics to 6. Each section's budget is split evenly; integer remainders go to its first
    topic, so the sums match the level split exactly.
    shortcut: a JD skill maps to an anchor only on an exact slug match; add aliases if
    real agendas fall back often.
    """
    seen: set[str] = set()
    groups: dict[Source, list[tuple[str, str | None, list[str]]]] = {
        "both": [],
        "jd": [],
        "resume": [],
    }

    def add(src: Source, name: str, skills: list[str], cap: int | None = None) -> None:
        key = slug(name)
        if key and key not in seen and len(groups[src]) < (cap or GROUP_CAPS[src]):
            seen.add(key)
            groups[src].append((key, key if key in anchor_keys else None, skills))

    for sf in fit.skills:
        add("jd" if sf.status == "missing" else "both", sf.skill, [sf.skill])
    for project in candidate.projects:
        add("resume", project.name, [])
    for key in anchor_keys:
        if sum(map(len, groups.values())) >= MIN_TOPICS:
            break
        add("jd", key, [], cap=MIN_TOPICS)  # padding may exceed the JD-only cap
    ordered = [(src, *item) for src in GROUP_CAPS for item in groups[src]]
    main = cfg.interview.main_block_s
    sections: list[Section] = ["concepts" if src == "jd" else "resume" for src, *_ in ordered]
    budgets = [0] * len(ordered)
    pairs: list[tuple[Section, Section]] = [("resume", "concepts"), ("concepts", "resume")]
    for sec, other in pairs:
        idxs = [i for i, s in enumerate(sections) if s == sec]
        if not idxs:
            continue
        # A section with no topics gives its time to the other one.
        share = level.split[sec] + (0 if other in sections else level.split[other])
        each, extra = divmod(round(share * main), len(idxs))
        for j, i in enumerate(idxs):
            budgets[i] = each + (extra if j == 0 else 0)
    entry_other: Literal[1, 2] = 2 if level.max_rung >= 2 else 1
    return [
        Topic(
            name=name,
            source=src,
            priority=i + 1,
            entry_rung=1 if src == "jd" else entry_other,
            budget_s=budgets[i],
            anchor_key=anchor,
            jd_skills=skills,
        )
        for i, (src, name, anchor, skills) in enumerate(ordered)
    ]
