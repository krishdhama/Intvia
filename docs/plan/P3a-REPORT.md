# P3a report: schemas, config, remaining pure logic

| | |
|---|---|
| Date | 2026-11-28 |
| Branch | `phase/P3a-schemas-config` (off `phase/P2-pure-logic`; local only, not pushed) |
| Plan | `docs/AUTONOMOUS_PLAN_P3_ONWARD.md` §P3 (built unattended) |
| Result | **Done.** 287 passed, 1 skipped (`pg`). `logic/` at **100% branch coverage**; whole engine 100%. mypy strict, ruff and pre-commit clean |

## 0. Phase mapping (autonomous plan → master plan)

The master plan (`docs/plan/00-MASTER-PLAN.md`) numbers the phases differently, so branches and reports use its numbers:

| Autonomous plan | Master plan phase | Branch | Report |
|---|---|---|---|
| S1 | P2 follow-up | `fix/stretch-revisit-skip-current` (off P2) | this report §5 |
| S2 | — (read-only) | — | this report §5 |
| S3 | P0 follow-up | `docs/setup-accounts-verify` (off P0) | this report §5 |
| P3 schemas, config, pure logic | **P3a** (first half of master P3 Engine and graph) | `phase/P3a-schemas-config` | `P3a-REPORT.md` |
| P4 providers and quota | **P1** Providers and probes (M0), plus the `quota.py` part of master P5 | `phase/P1-providers-quota` | `P1-REPORT.md` |
| P5 graph, engine, CLI | **P3b** (second half of master P3) | `phase/P3b-graph-engine-cli` | `P3b-REPORT.md` |
| P6 HTTP API | **P5** FastAPI layer | `phase/P5-api` | `P5-REPORT.md` |
| P7 simulator and golden set | **P4** Simulator and tuning (offline tier 1 only) | `phase/P4-simulator-golden` | `P4-REPORT.md` |
| P8 frontend with mock data | **P6** Frontend foundation (plus the pure logic of P7/P9) | `phase/P6-frontend-mock` (off P0) | `P6-REPORT.md` |

Branches stay stacked in the autonomous plan's order (P3a → P1 → P3b → P5 / P4), so the master plan's number order and the stacking order differ. No work item was dropped.

---

## 1. Results

| Check | Output |
|---|---|
| `uv run pytest` | `287 passed, 1 skipped` |
| `coverage report --include="engine/intvia/logic/*" --fail-under=100` | `TOTAL 565 stmts, 198 branches, 0 missed → 100%` |
| Whole engine coverage | 100% (1082 statements, 218 branches) |
| `uv run mypy engine api` | `Success: no issues found in 39 source files` |
| `ruff check` / `ruff format --check` / `pre-commit run --all-files` | Clean |
| Largest files | `config/models.py` 265, `tests/test_report.py` 259, `logic/policy.py` 239 (all ≤ 300) |

New tests:

| File | Tests | Covers |
|---|---|---|
| `test_schema_roundtrip.py` | 42 | model → JSON → model for **every** public model in `events`, `schemas`, `records` (a guard test fails if a new model is not listed); audio as base64; public `Turn` hides key points, hook, rephrase and refs |
| `test_validate.py` | 28 | setup checks (`jd_too_short`, `invalid_level`); **C6** `validate_hook` (2–12 words, verbatim after lower-case/whitespace collapse); hook overlap; key-point leak; every `write_turn` guardrail; quote check |
| `test_report.py` | 17 | outcome mapping, topic map, confidence series, skill coverage, ownership drop on JD topics, question rows, transcript, full `Report` with and without narrative (**hand-worked numbers in comments**) |
| `test_agenda.py` | 5 | `default_agenda` order (both → JD → resume), anchors, entry rungs, budgets matching the split exactly, caps, de-dupe, padding, empty section |
| `test_config.py` | +3 | all 15 anchor topics × 3 levels, full rubric per level, v1.1 blocks (`success_p`, `partial_report_min_scored`, rates) |

Commits:

1. `dc7d9a5` docs(plan): autonomous plan for P3 onward
2. `2a89530` feat(schemas,logic): full schemas and Report; default agenda, report sections, validators
3. this report, D-006 and `LIVE-CHECKS.md`

---

## 2. What was built

- **`events.py`:** `Turn` (public) and `TurnRecord` (internal, `audio_ref`/`rephrase_audio_ref`, `hook`, hidden `key_points`), with `TurnRecord.public(audio)`. `AnswerEvent` and `Turn` serialise bytes as base64 in JSON.
- **`schemas.py`:** `Project`, `Role`, `CandidateProfile`, `JobProfile`, `DomainCheck` (C12), `ParsedInputs`, `SkillFit`, `FitAnalysis`.
- **`records.py` (new):** `Exchange`, `WrittenTurn` (with `hook`), `AgendaDraft`, and the full `Report` (`ReportHeader` with `ended_early`, `DimensionScore`, `TopicMapRow`, `ConfPoint`, `SkillCoverage`, `QuestionRow`, `QuotedPoint`, `StudyItem`, `TranscriptLine`) plus `ReportNarrative` (3 strengths, 3 improvements, 5–8 study items).
- **Config:** `policy.yaml` and `levels.yaml` were already complete per TDD v1.1 from P2 (all blocks, 15 topics × 3 anchors, per-level rubrics). P3a only adds tests.
- **`logic/timing.default_agenda()`** (A-11), **`logic/report.py`** (all derived report sections and `build()`), **`logic/validate.py`** (`check_setup`, `validate_hook`, `hook_used`, `turn_errors`, `quote_ok`).

---

## 3. Assumptions (logged as D-006)

| # | Open point | Choice |
|---|---|---|
| B-1 | TDD puts `Exchange` and `Report` in `schemas.py`, but they need `TurnRecord` from `events.py`, which imports `schemas.BodyMetrics` | New module `records.py` for models that need `events` |
| B-2 | `default_agenda` shape | Groups both (≤ 4) → JD-only (≤ 4) → resume projects (≤ 2), fit order inside; padded to 6 with unused anchor topics (source `jd`); entry rung 1 for JD-only, 2 otherwise; each section's budget split evenly, remainder to its first topic; a section with no topics gives its time to the other. shortcut: anchor key only on an exact slug match |
| B-3 | "text must quote or clearly paraphrase the hook" (overlap test) | At least half of the hook's 3+ letter words appear in the line, and at least one |
| B-4 | Praise word list | `great, excellent, perfect, awesome, fantastic, brilliant, impressive, well done, good job, nice answer, good answer` (whole words) |
| B-5 | Counted answers for the report | Scored exchanges plus no-answers with signals; skipped never. A topic still `active` at report time is closed by the EMA rule; `pending` → `not_reached` |
| B-6 | Question rows | Turn kinds `question`, `follow_up`, `bridge`; rating rounded to 2 dp; summary "No answer" / "Skipped" |
| B-7 | Narrative unavailable | Justifications "Narrative unavailable", empty strengths/improvements/study plan; numbers unchanged |
| B-8 | Ownership on JD-only topics | Forced to `None` in the report even if the LLM rated it |
| B-9 | Plan says `@pytest.mark.live`; the repo (P0) already has `real` (deselected by default) | Keep `real`; `LIVE-CHECKS.md` gives the exact `-m real` commands |
| B-10 | JSON bytes | Pydantic writes URL-safe base64; the API (master P5) encodes `audio_mp3_b64` itself with standard base64 |

---

## 4. Live checks added

None in P3a (pure code). `docs/plan/LIVE-CHECKS.md` is created here, so later phases append to it.

---

## 5. Notes: side tasks S1–S3

- **S1** (`fix/stretch-revisit-skip-current`, commit `4e38831`, **unmerged**): `next_topic(..., leaving=current_topic)` skips the topic being left. The pinning test is flipped and a new test checks that a different mastered topic is chosen; plus a timing test. 194 passed; `logic/` 100%. Logged as **D-005 [PROPOSED]** on that branch only. This branch (P3a) and everything stacked on it keep the TDD behaviour, so D-numbers here start at D-006.
- **S2** (README blank line): the first commit's README (`4e84333`, still on `main`) is **UTF-16 LE with a BOM** (`FF FE`) and CRLF. Viewers that expect UTF-8 show a blank or garbled first line. This is what Windows PowerShell 5.1 writes for `echo … > README.md` or `Out-File` (its default encoding is UTF-16 LE). The P0 rewrite (`f59d71b`) is plain UTF-8 with no BOM, and `.gitattributes` (`text=auto eol=lf`) and `.editorconfig` (`charset = utf-8`) are correct. **Cause is not repo config, so no fix.** To avoid it in future: in PowerShell 5.1 use `Set-Content -Encoding utf8` (or PowerShell 7, whose default is UTF-8 without a BOM).
- **S3** (`docs/setup-accounts-verify`, commit `8300f14`): `SETUP-ACCOUNTS.md` now uses `GET /accounts/$CF_ACCOUNT_ID/tokens/verify` for account-owned tokens and names `/user/tokens/verify` for user-owned ones, with the source link. The [VERIFY] note is gone.

---

## 6. Not done (by scope)

- Agenda validation of LLM output (priority rule, budgets, anchor keys) is a node concern: it lands in P3b with `build_agenda`, reusing `timing.section` and `slug`.
- No network, no database.
