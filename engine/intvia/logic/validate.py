"""Pure checks on setup inputs and LLM-written turns (TDD §3.10, §5; v1.1 C6)."""

import re

from intvia.config.models import PolicyConfig

LEVELS = ("intern", "sde1", "sde2")
HOOK_MIN_WORDS = 2
HOOK_MAX_WORDS = 12
HOOK_MOVES = frozenset({"DEEPEN", "PROBE", "LATERAL", "SCAFFOLD", "CHALLENGE", "CLARIFY_BACK"})
# [ASSUMPTION] list in code (TDD §3.10 "no praise words"); whole-word, case-insensitive.
PRAISE_WORDS = (
    "great",
    "excellent",
    "perfect",
    "awesome",
    "fantastic",
    "brilliant",
    "impressive",
    "well done",
    "good job",
    "nice answer",
    "good answer",
)
_WORD = re.compile(r"[a-z0-9']+")


def collapse(text: str) -> str:
    """Lower-case and collapse whitespace: the C6 comparison form."""
    return " ".join(text.lower().split())


def words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def check_setup(jd_text: str, level: str, cfg: PolicyConfig) -> list[str]:
    """Error codes for POST /sessions fields (TDD §5): jd_too_short, invalid_level."""
    errors = []
    if len(jd_text.strip()) < cfg.uploads.min_jd_chars:
        errors.append("jd_too_short")
    if level not in LEVELS:
        errors.append("invalid_level")
    return errors


def validate_hook(hook: str | None, transcript: str) -> str | None:
    """C6: 2-12 words and a verbatim substring of the transcript. Returns an error or None."""
    if hook is None:
        return "hook is required for this move"
    h = collapse(hook)
    n = len(h.split())
    if not HOOK_MIN_WORDS <= n <= HOOK_MAX_WORDS:
        return f"hook must be {HOOK_MIN_WORDS}-{HOOK_MAX_WORDS} words, got {n}"
    if h not in collapse(transcript):
        return "hook must be a verbatim substring of the candidate's last answer"
    return None


def hook_used(text: str, hook: str) -> bool:
    """The line must quote or paraphrase the hook. [ASSUMPTION: overlap test] at least half
    of the hook's content words (3+ letters) appear in the line, and at least one."""
    content = {w for w in words(hook) if len(w) >= 3}
    if not content:
        return False
    shared = content & set(words(text))
    return len(shared) * 2 >= len(content)


def leaked_key_point(text: str, key_points: list[str]) -> str | None:
    """A key point appearing verbatim (after collapsing) in the spoken line leaks the answer."""
    line = collapse(text)
    return next((kp for kp in key_points if collapse(kp) and collapse(kp) in line), None)


def sentence_count(text: str) -> int:
    return len([s for s in re.split(r"[.!?]+", text) if s.strip()])


def turn_errors(
    text: str,
    key_points: list[str],
    concept: str,
    hook: str | None,
    move: str,
    transcript: str | None,
    asked_concepts: list[str],
    cfg: PolicyConfig,
) -> list[str]:
    """Every write_turn guardrail (TDD §3.10). Empty list = valid."""
    llm = cfg.llm
    errors = []
    if len(text.split()) > llm.max_question_words:
        errors.append(f"text must be at most {llm.max_question_words} words")
    if sentence_count(text) > llm.max_question_sentences:
        errors.append(f"text must be at most {llm.max_question_sentences} sentences")
    if re.search(r"[`*#]|^\s*[-•]", text, flags=re.MULTILINE):
        errors.append("text must be plain spoken English, no markdown or code")
    if collapse(concept) in {collapse(c) for c in asked_concepts}:
        errors.append(f"concept '{concept}' was already asked")
    leak = leaked_key_point(text, key_points)
    if leak is not None:
        errors.append("text must not contain a key point verbatim")
    praise = [p for p in PRAISE_WORDS if re.search(rf"\b{p}\b", text, flags=re.IGNORECASE)]
    if praise:
        errors.append(f"no praise words: {', '.join(praise)}")
    if move in HOOK_MOVES:
        hook_error = validate_hook(hook, transcript or "")
        if hook_error is not None:
            errors.append(hook_error)
        elif hook is not None and not hook_used(text, hook):
            errors.append("text must quote or clearly paraphrase the hook")
    return errors


def quote_ok(quote: str, transcript: str) -> bool:
    """Evidence and report quotes must be verbatim transcript substrings (empty is allowed)."""
    return not quote.strip() or collapse(quote) in collapse(transcript)
