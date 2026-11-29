"""analyze_answer: rate one answer against the level's anchors (TDD §3.2, §3.10)."""

from typing import Any

from intvia.config.models import LevelProfile
from intvia.graph.deps import Deps
from intvia.graph.nodes import open_exchange, with_open
from intvia.graph.prompts import data, render
from intvia.graph.state import InterviewState
from intvia.logic.validate import quote_ok
from intvia.providers.base import ProviderError
from intvia.providers.llm import Message, ask_structured
from intvia.schemas import AnswerAnalysis, Ratings


def safe_default(n_key_points: int, resume_topic: bool, intent: str = "answer") -> AnswerAnalysis:
    """Neutral: intent answer, all ratings 3, coverage 0.5, A = S = 3 (TDD §3.2)."""
    return AnswerAnalysis.model_validate(
        {
            "intent": intent,
            "ratings": Ratings(
                correctness=3, depth=3, problem_solving=3, ownership=3 if resume_topic else None
            ),
            "key_points_covered": list(range(n_key_points // 2)),
            "assertiveness": 3,
            "specificity": 3,
            "answer_summary": "Answer recorded; automatic rating unavailable.",
        }
    )


def quote_errors(analysis: AnswerAnalysis, transcript: str) -> list[str]:
    bad = [k for k, e in analysis.evidence.items() if not quote_ok(e.quote, transcript)]
    return (
        [f"evidence quote for {', '.join(bad)} is not verbatim from the transcript"] if bad else []
    )


def messages(
    level: LevelProfile,
    topic: str,
    resume_topic: bool,
    rung: int,
    question: str,
    key_points: list[str],
    transcript: str,
    recent: list[str],
) -> list[Message]:
    """The analyze_answer prompt; also used by the golden-set evaluator."""
    rubric = "\n".join(
        f"  {dim}: " + " / ".join(f"{k}: {v}" for k, v in anchors.items())
        for dim, anchors in level.rubric.items()
    )
    return render(
        "analyze_answer",
        level_label=level.label,
        rubric=rubric,
        resume_topic="yes" if resume_topic else "no",
        topic=topic,
        rung=str(rung),
        question=question,
        key_points="; ".join(f"[{i}] {kp}" for i, kp in enumerate(key_points)) or "none",
        recent=data("recent_exchanges", "\n\n".join(recent) or "none"),
        transcript=data("transcript", transcript),
    )


def analyze_answer(state: InterviewState, deps: Deps) -> dict[str, Any]:
    ex = open_exchange(state)
    question = ex.turn
    transcript = ex.transcript or ""
    topic = next((t for t in state["agenda"] if t.name == state.get("current_topic")), None)
    resume_topic = topic is not None and topic.source != "jd"
    if not transcript:  # empty transcript is treated as dont_know, no LLM call (TDD §3.2)
        return {"history": with_open(state, analysis=safe_default(0, resume_topic, "dont_know"))}
    recent = [
        f"Q: {e.turn.text}\nA: {e.transcript or ''}"
        for e in state["history"][-3:-1]
        if e.transcript
    ]
    msgs = messages(
        deps.level(state),
        topic.name if topic else "warm-up (background)",
        resume_topic,
        question.rung,
        question.text,
        question.key_points,
        transcript,
        recent,
    )
    default = safe_default(len(question.key_points), resume_topic)
    try:
        out = ask_structured(
            deps.llm,
            msgs,
            AnswerAnalysis,
            temperature=deps.cfg.llm.temperature_analyze,
            node="analyze_answer",
            default=default,
            check=lambda a: quote_errors(a, transcript),
        )
        analysis = out.value
    except ProviderError:
        analysis = default
    return {"history": with_open(state, analysis=analysis)}
