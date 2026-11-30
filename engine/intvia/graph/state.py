"""InterviewState per TDD §3.3 (v1.1), plus the setup and wiring fields the engine needs."""

from datetime import datetime
from typing import Any, TypedDict

from intvia.events import Level, Move, TurnRecord
from intvia.logic.policy import Decision
from intvia.records import Exchange, Report
from intvia.schemas import CandidateProfile, DomainCheck, FitAnalysis, JobProfile, Topic, TopicState


class InterviewState(TypedDict, total=False):
    session_id: str
    level: Level
    resume_text: str  # parsed in memory by engine.start; purged with the thread at report time
    jd_text: str
    candidate: CandidateProfile
    job: JobProfile
    domain_check: DomainCheck  # C12
    fit: FitAnalysis
    agenda: list[Topic]
    topic_states: dict[str, TopicState]
    current_topic: str | None
    extensions_done: int  # C1
    difficulty: int  # clamped to the level band
    last_turn: TurnRecord  # what was emitted last (may be a nudge)
    pending_event: dict[str, Any] | None  # the resumed event, audio already stripped (C5)
    silence_rung: int  # 0 = none yet for the current turn
    history: list[Exchange]  # history[-1] is the open question
    running_summary: str
    asked_concepts: list[str]
    started_at: datetime | None  # None until engine.begin() (C11)
    next_move: Move | None
    decision: Decision | None  # choose_move -> extend_agenda / write_turn [ASSUMPTION]
    stt_fallback: bool  # sticky once STT fails
    recent_p: list[float]  # C2
    since_change: int  # C2
    report: Report | None
    error_code: str | None  # setup failure: resume_unreadable | unsupported_role | ...
    warning: str | None  # resume_not_software (C12)
    ended_early: bool  # C9 partial report
