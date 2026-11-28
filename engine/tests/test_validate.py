"""Setup-input checks and write_turn guardrails, incl. the C6 hook check (TDD §3.10, §5)."""

import pytest

from intvia.config.models import PolicyConfig
from intvia.logic import validate

JD_OK = "x" * 200
ANSWER = "I put  Redis in FRONT of the product endpoint and set a short TTL on each key."


@pytest.mark.parametrize(
    ("jd", "level", "expected"),
    [
        (JD_OK, "sde1", []),
        ("  " + "x" * 199 + "   ", "intern", ["jd_too_short"]),  # stripped before counting
        (JD_OK, "senior", ["invalid_level"]),
        ("short", "cto", ["jd_too_short", "invalid_level"]),
    ],
)
def test_check_setup(policy: PolicyConfig, jd: str, level: str, expected: list[str]) -> None:
    assert validate.check_setup(jd, level, policy) == expected


@pytest.mark.parametrize(
    ("hook", "error"),
    [
        ("redis in front", None),
        ("Redis   in\nfront of the PRODUCT endpoint", None),  # case and whitespace collapse
        (None, "hook is required"),
        ("redis", "must be 2-12 words, got 1"),
        ("one two three four five six seven eight nine ten eleven twelve thirteen", "got 13"),
        ("redis behind the endpoint", "verbatim substring"),
    ],
)
def test_validate_hook(hook: str | None, error: str | None) -> None:
    result = validate.validate_hook(hook, ANSWER)
    if error is None:
        assert result is None
    else:
        assert result is not None and error in result


@pytest.mark.parametrize(
    ("text", "hook", "used"),
    [
        ("You put Redis in front; what happens on a miss?", "redis in front", True),
        ("Why a short TTL there?", "short ttl on each key", True),  # 2 of 4
        ("How would you invalidate each entry?", "short ttl on each key", False),  # 1 of 4
        ("Anything at all", "a b", False),  # no content words of 3+ letters
    ],
)
def test_hook_used(text: str, hook: str, used: bool) -> None:
    assert validate.hook_used(text, hook) is used


def test_leaked_key_point() -> None:
    kps = ["", "cache invalidation on write"]
    assert validate.leaked_key_point("Think about Cache  invalidation on WRITE.", kps) == kps[1]
    assert validate.leaked_key_point("How would you keep it fresh?", kps) is None


def _errors(policy: PolicyConfig, **kw: object) -> list[str]:
    args: dict[str, object] = {
        "text": "You put Redis in front of it; how do you keep entries fresh?",
        "key_points": ["invalidate on write", "ttl", "versioned keys"],
        "concept": "cache freshness",
        "hook": "redis in front",
        "move": "DEEPEN",
        "transcript": ANSWER,
        "asked_concepts": ["cache basics"],
        "cfg": policy,
    }
    return validate.turn_errors(**(args | kw))  # type: ignore[arg-type]


def test_valid_turn_has_no_errors(policy: PolicyConfig) -> None:
    assert _errors(policy) == []


@pytest.mark.parametrize(
    ("override", "fragment"),
    [
        ({"text": "You put Redis in front " + "word " * 36}, "at most 40 words"),
        ({"text": "Redis in front. Why? And then?"}, "at most 2 sentences"),
        ({"text": "You put **Redis** in front; why?"}, "no markdown"),
        ({"text": "- Redis in front, why?"}, "no markdown"),
        ({"concept": "Cache  Basics"}, "already asked"),
        ({"text": "Redis in front: did you use versioned keys?"}, "key point verbatim"),
        ({"text": "Great, Redis in front. Why?"}, "no praise words: great"),
        ({"hook": None}, "hook is required"),
        ({"text": "How do you keep entries fresh?"}, "paraphrase the hook"),
    ],
)
def test_turn_errors(policy: PolicyConfig, override: dict[str, object], fragment: str) -> None:
    errors = _errors(policy, **override)
    assert len(errors) == 1 and fragment in errors[0], errors


def test_switch_needs_no_hook(policy: PolicyConfig) -> None:
    assert _errors(policy, move="SWITCH", hook=None, transcript=None) == []


def test_missing_transcript_fails_hook(policy: PolicyConfig) -> None:
    assert "verbatim substring" in _errors(policy, transcript=None)[0]


def test_quote_ok() -> None:
    assert validate.quote_ok("redis  in FRONT", ANSWER)
    assert validate.quote_ok("  ", ANSWER)
    assert not validate.quote_ok("memcached", ANSWER)
