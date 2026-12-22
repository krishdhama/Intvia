"""The 6 personas of build prompt §9, offline: a seeded scripted candidate plus the persona-aware
analysis the fake LLM returns for its answers.

The candidate picks each answer's quality from its skill, the question's difficulty and rung,
and seeded noise. It writes that quality into the transcript as a marker that the fake
analyzer reads back, so signal distributions match the persona without any network call.
shortcut: quality is a linear skill model; real LLM personas (tier 2/3) replace it in M2.
"""

import random
import re
from dataclasses import dataclass

from intvia.events import AnswerEvent, ControlEvent, SilenceEvent, SpeechSegment, SpeechTimeline
from intvia.providers.fake_brain import analysis as plain_analysis
from intvia.schemas import AnswerAnalysis, Ratings

Event = AnswerEvent | SilenceEvent | ControlEvent
MARK = re.compile(r"\[sim c=(\d) d=(\d) p=(\d) a=(\d) s=(\d) kp=([\d.]+) i=(\w+)\]")


@dataclass(frozen=True)
class Persona:
    name: str
    skill: float  # 0-1: how good answers are at difficulty 3, rung 2
    assertive: int  # A rating 1-5
    specific: int  # S rating 1-5
    silent_share: float = 0.0  # share of questions answered with silence (rung 1 -> 3)
    latency_s: float = 3.0  # seconds before first speech
    pause_s: float = 0.6  # typical pause between speech segments
    answer_s: float = 45.0  # spoken length
    fillers: int = 0  # filler words per answer
    wrong: bool = False  # confidently wrong: correctness stays low whatever the skill


PERSONAS = {
    p.name: p
    for p in (
        Persona("strong", skill=0.95, assertive=5, specific=5, latency_s=2, answer_s=50),
        Persona("average", skill=0.62, assertive=3, specific=3, latency_s=5, answer_s=40, fillers=2),
        Persona("silent", skill=0.45, assertive=2, specific=2, silent_share=0.5, latency_s=12, answer_s=20),
        Persona("rambling", skill=0.55, assertive=4, specific=1, answer_s=180, pause_s=1.5, fillers=6),
        Persona("nervous", skill=0.8, assertive=1, specific=3, latency_s=16, pause_s=4.0, fillers=10),
        Persona("confidently_wrong", skill=0.5, assertive=5, specific=4, wrong=True, latency_s=1),
    )
}  # fmt: skip


def _r(x: float) -> int:
    return max(1, min(5, round(x)))


class Candidate:
    """Answers one question at a time; deterministic for a given seed."""

    def __init__(self, persona: Persona, seed: int = 7) -> None:
        self.p = persona
        self.rng = random.Random(f"{persona.name}-{seed}")
        self.silence_rung = 0

    def respond(self, difficulty: int, rung: int, warmup: bool) -> Event:
        """The next event for the current question. Silence climbs rungs 1 -> 2 -> 3."""
        if self.silence_rung or (not warmup and self.rng.random() < self.p.silent_share):
            self.silence_rung += 1
            rung_ = min(3, self.silence_rung)
            if rung_ == 3:
                self.silence_rung = 0
            return SilenceEvent(phase="pre_answer", seconds=12, rung=rung_)
        return self.answer(difficulty, rung)

    def answer(self, difficulty: int, rung: int) -> AnswerEvent:
        p = self.p
        level = p.skill - 0.12 * (difficulty - 3) - 0.08 * (rung - 2) + self.rng.gauss(0, 0.08)
        quality = 1 + 4 * max(0.0, min(1.0, level))
        correct = _r(1.5 + self.rng.random()) if p.wrong else _r(quality)
        depth = _r(2 if p.wrong else quality - 0.3)
        kp = 0.1 if p.wrong else max(0.0, min(1.0, level))
        words = ["I", "would", "start", "with", "the", "basics"] + ["um"] * p.fillers
        words += ["and", "measure", "it", "with", "real", "numbers"] * 3
        marker = f"[sim c={correct} d={depth} p={_r(quality)} a={p.assertive} s={p.specific} kp={kp:.2f} i=answer]"
        return AnswerEvent(text=" ".join(words) + " " + marker, timeline=self.timeline())

    def timeline(self) -> SpeechTimeline:
        p = self.p
        start = p.latency_s + self.rng.uniform(0, 1)
        n = max(2, int(p.answer_s // 10))
        seg = (p.answer_s - p.pause_s * (n - 1)) / n
        segments, t = [], start
        for _ in range(n):
            segments.append(SpeechSegment(start_ts=t, end_ts=t + seg))
            t += seg + p.pause_s
        return SpeechTimeline(
            question_end_ts=0.0,
            first_speech_ts=start,
            segments=segments,
            pauses=[p.pause_s] * (n - 1),
        )


def analyze(transcript: str, key_points: list[str]) -> AnswerAnalysis:
    """Persona-aware fake analysis: reads the candidate's marker; plain rules otherwise."""
    m = MARK.search(transcript)
    if m is None:
        return plain_analysis(transcript, key_points)
    c, d, ps, a, s = (int(x) for x in m.groups()[:5])
    n_cover = round(float(m.group(6)) * len(key_points))
    return AnswerAnalysis.model_validate(
        {
            "intent": m.group(7),
            "ratings": Ratings(correctness=c, depth=d, problem_solving=ps, ownership=ps),
            "key_points_covered": list(range(n_cover)),
            "assertiveness": a,
            "specificity": s,
            "answer_summary": f"simulated answer c={c} d={d}",
        }
    )
