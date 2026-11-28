"""Clock, phases and next-topic selection (TDD §3.7, v1.1 C1/C11)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from intvia.config.models import InterviewCfg, PolicyConfig
from intvia.schemas import Topic, TopicState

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
    leaving: str | None = None,
) -> NextTopic:
    """Pick what follows a SWITCH: a topic, an agenda extension, a stretch revisit or WRAP.

    `allow_extend=False` is used for the re-run after `extend_agenda`, so one extension
    that leaves <= 2 topics pending cannot trigger another at once (A-3).
    `leaving` is the topic being left; it is never its own stretch revisit (D-005).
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
            if states[t.name].status == "mastered"
            and not states[t.name].revisited
            and t.name != leaving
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
