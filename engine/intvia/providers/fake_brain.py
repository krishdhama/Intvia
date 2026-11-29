"""Rule-based replies for every LLM schema: offline interviews for the CLI (--fake), tests and
the simulator. Deterministic; reads the same <data> blocks the real prompts carry.
"""

import re
from collections.abc import Callable
from itertools import count
from typing import Any

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.logic import timing
from intvia.logic.validate import words
from intvia.providers.fakes import Responder, ScriptedLLM
from intvia.providers.llm import Message
from intvia.records import AgendaDraft, QuotedPoint, ReportNarrative, StudyItem, WrittenTurn
from intvia.schemas import (
    AnswerAnalysis,
    CandidateProfile,
    DomainCheck,
    FitAnalysis,
    JobProfile,
    ParsedInputs,
    Project,
    Ratings,
    SkillFit,
    Topic,
)

SKILLS = (
    "python", "java", "javascript", "typescript", "go", "sql", "postgres", "mysql", "redis",
    "caching", "docker", "kubernetes", "react", "git", "testing", "rest", "kafka", "aws",
    "linux", "concurrency", "hashing", "networking", "authentication", "oop", "graphql",
)  # fmt: skip
SOFTWARE_WORDS = ("software", "developer", "engineer", "sde", "backend", "frontend", "full-stack")
HEDGES = ("i think", "maybe", "not sure", "probably", "i guess")
_BLOCK = re.compile(r'<data id="\w+" kind="(\w+)">\n(.*?)\n</data id="\w+">', flags=re.DOTALL)

AnalysisFn = Callable[[str, list[str]], AnswerAnalysis]


def _grab(pattern: str, text: str) -> str:
    found = re.search(pattern, text)
    if found is None:
        raise ValueError(f"fake brain: {pattern!r} not in prompt")
    return found.group(1)


def blocks(messages: list[Message]) -> dict[str, str]:
    return {k: v for m in messages for k, v in _BLOCK.findall(m["content"])}


def _found(text: str) -> list[str]:
    low = set(words(text))
    return [s for s in SKILLS if s in low]


def parse(messages: list[Message]) -> ParsedInputs:
    b = blocks(messages)
    resume, jd = b.get("resume", ""), b.get("jd", "")
    projects = [
        Project(name=line.split(":", 1)[1].split("(")[0].strip(), tech=_found(line))
        for line in resume.splitlines()
        if line.lower().startswith("project:")
    ]
    low_jd = jd.lower()
    return ParsedInputs(
        candidate=CandidateProfile(skills=_found(resume), projects=projects),
        job=JobProfile(title=jd.splitlines()[0][:80] if jd else "Role", required_skills=_found(jd)),
        domain_check=DomainCheck(
            jd_is_software_role=any(w in low_jd for w in SOFTWARE_WORDS),
            resume_is_software=bool(_found(resume)),
            reason="keyword check (fake brain)",
        ),
    )


def fit(messages: list[Message]) -> FitAnalysis:
    b = blocks(messages)
    cand = CandidateProfile.model_validate_json(b["candidate_profile"])
    job = JobProfile.model_validate_json(b["job_profile"])
    in_projects = {t for p in cand.projects for t in p.tech}
    return FitAnalysis(
        skills=[
            SkillFit(
                skill=s,
                status="strong"
                if s in in_projects
                else "claimed"
                if s in cand.skills
                else "missing",
            )
            for s in job.required_skills
        ]
    )


def analysis(transcript: str, key_points: list[str]) -> AnswerAnalysis:
    """Longer, more specific answers rate higher; hedges lower assertiveness."""
    low = transcript.lower()
    if "what do you mean" in low or "could you clarify" in low:
        intent = "clarification_request"
    elif "tell me the answer" in low or "my score" in low:
        intent = "meta_request"
    elif "don't know" in low or "no idea" in low:
        intent = "dont_know"
    else:
        intent = "answer"
    n = len(transcript.split())
    r = 2 if n < 8 else 3 if n < 25 else 4 if n < 60 else 5
    tokens = set(words(transcript))
    covered = [
        i for i, kp in enumerate(key_points) if set(words(kp)) & tokens - {"a", "the", "for"}
    ]
    return AnswerAnalysis.model_validate(
        {
            "intent": intent,
            "ratings": Ratings(correctness=r, depth=r, problem_solving=r, ownership=r),
            "key_points_covered": covered,
            "assertiveness": 2 if any(h in low for h in HEDGES) else 4,
            "specificity": 4 if re.search(r"\d", transcript) else 3 if n >= 25 else 2,
            "answer_summary": " ".join(transcript.split()[:12]),
        }
    )


class FakeBrain:
    def __init__(
        self, cfg: PolicyConfig, levels: LevelsConfig, analyze: AnalysisFn = analysis
    ) -> None:
        self.cfg = cfg
        self.levels = levels
        self.analyze = analyze
        self.n = count(1)

    def agenda(self, messages: list[Message]) -> AgendaDraft:
        system = messages[0]["content"]
        b = blocks(messages)
        keys = list(self.levels.anchors)
        if "nearly used up" in system:
            existing = set(_grab(r"existing topic name: (.*?)\.\n", system).split(", "))
            fresh = [k for k in keys if k not in existing][:3]
            return AgendaDraft(
                topics=[
                    Topic(name=k, source="jd", priority=1, entry_rung=1, budget_s=180, anchor_key=k)
                    for k in fresh
                ]
            )
        level = next(
            p for p in self.levels.levels.values() if f"for a {p.label} candidate" in system
        )
        cand = CandidateProfile.model_validate_json(b["candidate_profile"])
        topics = timing.default_agenda(
            FitAnalysis.model_validate_json(b["fit"]), cand, keys, level, self.cfg
        )
        return AgendaDraft(topics=topics)

    def answer(self, messages: list[Message]) -> AnswerAnalysis:
        b = blocks(messages)
        kp_line = re.search(r"Hidden key points: (.*)", messages[1]["content"])
        kps = re.findall(r"\[\d+\] ([^;]+)", kp_line.group(1)) if kp_line else []
        return self.analyze(b.get("transcript", ""), [k.strip() for k in kps])

    def turn(self, messages: list[Message]) -> WrittenTurn:
        system = messages[0]["content"]
        b = blocks(messages)
        topic = _grab(r"Topic: (\S+)", messages[1]["content"])
        rung = int(_grab(r"at rung (\d)", system))
        transcript = b.get("transcript", "")
        n = next(self.n)
        name = topic.replace("_", " ")
        hook = None
        if "copied verbatim" in system:
            hook = " ".join(transcript.split()[:4])
            text = f"You said {hook}. How does that hold up for {name} in case {n}?"
        else:
            text = f"Let's talk about {name}. How would you explain it at depth {rung}?"
        return WrittenTurn(
            text=text,
            rephrase=f"In simple terms, what is {name}?",
            key_points=[f"core idea {name}", f"trade-off {name}", f"failure mode {name}"],
            concept=f"{topic}-{n}",
            rung=rung,
            difficulty=3,
            hook=hook,
        )

    def narrative(self, messages: list[Message]) -> ReportNarrative:
        dims = ("correctness", "depth", "problem_solving", "communication", "ownership")
        return ReportNarrative(
            dimension_justifications={d: f"Based on the answers given ({d})." for d in dims},
            strengths=[QuotedPoint(point=f"Strength {i}") for i in range(1, 4)],
            improvements=[QuotedPoint(point=f"Improvement {i}") for i in range(1, 4)],
            study_plan=[
                StudyItem(
                    topic=f"Topic {i}", what_to_practice="Practise explaining it aloud.", priority=i
                )
                for i in range(1, 6)
            ],
        )

    def responders(self) -> dict[str, Responder]:
        return {
            "ParsedInputs": parse,
            "FitAnalysis": fit,
            "AgendaDraft": self.agenda,
            "AnswerAnalysis": self.answer,
            "WrittenTurn": self.turn,
            "ReportNarrative": self.narrative,
        }


def fake_llm(cfg: PolicyConfig, levels: LevelsConfig, **kw: Any) -> ScriptedLLM:
    """A ScriptedLLM wired to a FakeBrain; queue items still take precedence."""
    on_usage = kw.pop("on_usage", None)
    llm = ScriptedLLM(responders=FakeBrain(cfg, levels, **kw).responders())
    if on_usage is not None:
        llm.on_usage = on_usage
    return llm
