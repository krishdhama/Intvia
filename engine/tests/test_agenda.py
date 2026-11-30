"""timing.default_agenda(): the deterministic build_agenda fallback (TDD §3.2, §3.7; A-11)."""

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.logic import timing
from intvia.schemas import CandidateProfile, FitAnalysis, Project, Topic


def _fit(*pairs: tuple[str, str]) -> FitAnalysis:
    return FitAnalysis.model_validate({"skills": [{"skill": s, "status": st} for s, st in pairs]})


def _cand(*projects: str) -> CandidateProfile:
    return CandidateProfile(projects=[Project(name=p) for p in projects])


def _sections(agenda: list[Topic]) -> dict[str, int]:
    out = {"resume": 0, "concepts": 0}
    for t in agenda:
        out[timing.section(t)] += t.budget_s
    return out


def test_order_sources_anchors_and_budgets(policy: PolicyConfig, levels: LevelsConfig) -> None:
    fit = _fit(("Caching", "strong"), ("Kubernetes", "missing"), ("Testing", "claimed"))
    agenda = timing.default_agenda(
        fit, _cand("Shop App", "Chat Bot"), list(levels.anchors), levels.levels["sde1"], policy
    )
    names = [(t.name, t.source, t.anchor_key) for t in agenda]
    assert names == [
        ("caching", "both", "caching"),
        ("testing", "both", "testing"),
        ("kubernetes", "jd", None),
        ("database_indexing", "jd", "database_indexing"),  # padding to 6 from the anchors
        ("shop_app", "resume", None),
        ("chat_bot", "resume", None),
    ]
    assert [t.priority for t in agenda] == [1, 2, 3, 4, 5, 6]
    assert [t.entry_rung for t in agenda] == [2, 2, 1, 1, 2, 2]
    assert agenda[0].jd_skills == ["Caching"] and agenda[3].jd_skills == []
    # sde1 split 50/50 of 1500 s: 750 over 4 resume topics (187 + remainder 2), 750 over 2.
    assert [t.budget_s for t in agenda] == [189, 187, 375, 375, 187, 187]
    assert _sections(agenda) == {"resume": 750, "concepts": 750}


def test_caps_dedupe_and_empty_names(policy: PolicyConfig, levels: LevelsConfig) -> None:
    skills = [(f"skill {i}", "strong") for i in range(6)] + [
        ("Skill 0", "missing"),
        ("!!", "missing"),
    ]
    agenda = timing.default_agenda(
        _fit(*skills), _cand("a", "b", "c"), [], levels.levels["intern"], policy
    )
    sources = [t.source for t in agenda]
    assert sources == ["both"] * 4 + ["resume"] * 2  # caps 4 + 2; duplicate and "!!" dropped
    # No concept topics: the resume section takes the whole main block.
    assert _sections(agenda) == {"resume": 1500, "concepts": 0}


def test_padding_only(policy: PolicyConfig, levels: LevelsConfig) -> None:
    agenda = timing.default_agenda(
        FitAnalysis(), CandidateProfile(), list(levels.anchors), levels.levels["sde2"], policy
    )
    assert len(agenda) == 6  # padding fills to the 6-topic minimum
    assert {t.source for t in agenda} == {"jd"}
    assert _sections(agenda) == {"resume": 0, "concepts": 1500}


def test_entry_rung_respects_max_rung_one(policy: PolicyConfig, levels: LevelsConfig) -> None:
    level = levels.levels["intern"].model_copy(update={"max_rung": 1})
    agenda = timing.default_agenda(_fit(("caching", "strong")), _cand(), [], level, policy)
    assert agenda[0].entry_rung == 1


def test_slug() -> None:
    assert timing.slug("  Database Indexing (SQL) ") == "database_indexing_sql"
