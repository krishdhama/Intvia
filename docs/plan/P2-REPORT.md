# P2 report: Pure logic

| | |
|---|---|
| Date | 2026-11-26 |
| Branch | `phase/P2-pure-logic` (off `phase/P0-repo-tooling`; local only, not pushed) |
| Plan | `docs/plan/P2-pure-logic.md` (pre-approved; built unattended) |
| Result | **Done.** 192 passed, 1 skipped (the `pg` smoke test). `logic/` at **100% branch coverage**. mypy strict, ruff and pre-commit clean |

---

## 1. Results

| Check | Output |
|---|---|
| `uv run pytest` | `192 passed, 1 skipped` |
| `uv run coverage report --include="engine/intvia/logic/*" --fail-under=100` | `TOTAL 375 stmts, 118 branches, 0 missed → 100%` |
| Whole engine coverage | 100% (734 statements, 138 branches) |
| `uv run mypy engine api` | `Success: no issues found in 32 source files` |
| `uv run ruff check .` / `ruff format --check .` | Clean |
| `uv run pre-commit run --all-files` | All hooks pass |
| Largest files | `config/models.py` 265 lines, `logic/policy.py` 239 lines (all under ~300) |

Coverage by module (branch):

| Module | Stmts | Branches | Cover |
|---|---|---|---|
| `logic/policy.py` | 130 | 56 | 100% |
| `logic/scoring.py` | 57 | 14 | 100% |
| `logic/signals.py` | 57 | 10 | 100% |
| `logic/body.py` | 51 | 16 | 100% |
| `logic/timing.py` | 49 | 16 | 100% |
| `logic/difficulty.py` | 21 | 6 | 100% |
| `logic/silence.py` | 10 | 0 | 100% |

Tests per file (192 + 1 skipped):

| File | Tests | Covers |
|---|---|---|
| `test_policy_rows.py` | 37 | **Table: one case per row** (R, 0 ×3, 1 ×2, 2, 3 ×2, 4 ×2, 5 ×3, 6 ×2, 7, 8, 9, 9-sde2 ceiling, 9-sde2 after ceiling, 10, 11, 11 overflow, cap on turns, cap on time); silence rungs; **C3**; warm-up; inputs not mutated |
| `test_timing.py` | 31 | remaining time, every phase, `next_topic` (fit/trim, deficit, ties, extension conditions, revisit, wrap) |
| `test_signals.py` | 23 | K/A/S/F/L/C/P, typed defaults, fillers, no-answer, EMA |
| `test_config.py` | 20 | Real files load (v1.1 values checked); 15 invalid-config cases rejected |
| `test_body.py` | 16 | Camera off, face missing, frame-weighted aggregation, bands, tips |
| `test_scoring.py` | 16 | Weights, renormalisation, no-answer, skipped, labels, rounding (hand-computed) |
| `test_difficulty.py` | 14 | Start, raise, lower, hold, cooldown, clamps, window |
| `test_silence.py` | 10 | Think-time table, plan, **line per silence rung** |
| `test_policy_switch.py` | 8 | SWITCH → fresh topic / extension / `switch_topic` re-run / revisit / wrap / trimmed budget |
| `test_no_body_in_routing.py` | 6 | **Signature test (FR-34)** + a check that the walker does find body metrics on `AnswerEvent` |
| `test_events.py` | 5 | Answer needs audio or text; discriminator; rung bound |
| others (P0) | 6 + 1 skipped | smoke, settings, pg |

Required tests:

| Requirement | Where |
|---|---|
| 100% branch coverage on `logic/` | CI gate (activates now that `logic/` exists) and local run above |
| C3: first answer K = 0.2, C = 0.8 → CHALLENGE | `test_c3_first_answer_confidently_wrong_is_challenged`, plus `test_c3_guard_holds_even_when_first_score_is_below_040` (P = 0.34 on the first answer → still CHALLENGE; the second such answer → rule 6 SWITCH) |
| No body metrics reach policy/difficulty | `test_no_body_in_routing.py` |
| Table-driven policy rows and silence rungs | `test_policy_row` (26 rows), `test_nudge_line_per_rung`, `test_silence_rungs_set_and_reset` |
| Difficulty start/raise/lower/clamp/cooldown | `test_difficulty.py` |
| Scoring weights, renormalisation, labels, hand-computed | `test_scoring.py` (working shown in comments) |

Commits:

1. `f327eea` docs(plan): P2 plan
2. `a8c7b24` chore(config): YAML + models + loader
3. `79c52f2` feat(logic): events, schemas, signals
4. `4651382` feat(logic): difficulty, silence
5. `6c1d530` feat(logic): timing
6. `960eeda` feat(logic): policy
7. `db4fef5` feat(logic): scoring, body
8. this report + D-004

---

## 2. Deviations from the plan

| # | Deviation | Why |
|---|---|---|
| 1 | Ruff rule **SIM300 disabled** project-wide | It reads the TDD's signal names (`sig.K`, `sig.P`) as constants and demands `0.40 > sig.K`. Readability wins |
| 2 | E501 off for `test_policy_rows.py` only | The row table reads best as one row per line |
| 3 | `engine/tests/policy_helpers.py` added | Builders shared by the two policy test files |
| 4 | `test_events.py` added | `events.py` validator was the only uncovered code in the engine |
| 5 | `Decision.rule` field (e.g. `"7"`, `"8+cap"`) | Lets tests and the P3 `turn` log say which row fired. Not in the TDD |
| 6 | `Decision.kind` gives the turn kind | TDD §3.1 maps moves to kinds in prose. Keeping that mapping in `logic/` follows "every `if` that changes behaviour lives in `logic/`" |

---

## 3. Assumptions and TDD ambiguities

All are logged as **D-004** in `docs/DECISIONS.md`. A-1 to A-14 are in the plan (§6); A-15 to A-18 came up during the build.

| # | Where the TDD was open or contradictory | What I chose |
|---|---|---|
| A-1 | `choose_move(state, event, signals, analysis, now, cfg)` needs the full graph state, and an answer event carries `body_metrics` | `choose_move(ctx, event, cfg, level)` with a small `PolicyContext` and an `AnswerOutcome` (intent, empty, signals). Body metrics cannot be passed in |
| A-2 | §3.6 "Every SWITCH picks the next topic…" doesn't say whether the policy or the node does it | The policy calls `timing.next_topic` and returns the final move |
| A-3 | **Contradiction-in-practice:** after an extension adds 2 topics, "pending ≤ 2" is true again, so the re-run would extend again | `switch_topic()` re-runs with `allow_extend=False` |
| A-4 | Warm-up rules beyond "automatic SWITCH" | Rows R and 0–4 still apply; anything else → SWITCH, kind `question` |
| A-5 | Outcome of the active topic on WRAP | Normal outcome rule (solid if EMA ≥ 0.6, else struggling) |
| A-6 | Row 0 (Skip) runs before rule 1, so a Skip with ≤ 2 min left reaches `next_topic` with no time | WRAP |
| A-7 | Ties between sections and topics | Deficit, then priority, then agenda order |
| A-8 | K when the question has no key points (template fallback) | Coverage dropped, weights renormalised |
| A-9 | Fluency's answer duration; latency with no speech onset | Last segment end − first segment start; typed default L |
| A-10 | No-answer A, F, L, S (TDD sets only K = C = P = 0) | All 0 |
| A-11 | `default_agenda()` is listed in the master plan's FR-11 row as P2, but it's not in the P2 scope list and needs `FitAnalysis` | Deferred to P3 |
| A-12 | Float noise at the 0.70 / 0.55 boundaries | Mean rounded to 9 decimals |
| A-13 | Rounding mode; nothing rated | Half up; 0 and "Needs practice" |
| A-14 | Body tips beyond the one example | 5 rules in a fixed order, padded with neutral tips to 2, capped at 3 |
| A-15 | Rule 2 says P = 0 "updates the topic EMA", but silence events skip `score_signals` in the graph | The policy folds P = 0 into the topic score. The node feeds P = 0 to the controller when `decision.no_answer` is set |
| A-16 | Who increments `turns` | `signals.record_scored` (scored answers and no-answers); clarifications don't |
| A-17 | The topic cap converting the sde2 ceiling CHALLENGE or a DEEPEN into SWITCH | Outcome by EMA, not `mastered` |
| A-18 | Length of `recent_p` | Last 4 only |

**One behaviour needs your decision (kept as the TDD says for now):**
- **Stretch revisit can pick the topic that was just mastered.** When the last pending topic is mastered and no extension is possible, §3.7 picks the "highest-priority mastered topic", which can be that same topic. The interview then re-enters it at max rung straight away.
  - Pinned by `test_just_mastered_topic_is_itself_a_revisit_candidate`.
  - Suggested fix: exclude the topic being left (a one-line filter in `next_topic`).

---

## 4. Not done (by scope)

- `Report` and its derived sections (topic map, skill coverage, confidence series, question rows): P3, with the `Report` schema.
- `timing.default_agenda()`: P3 (A-11).
- The end-of-turn "unfinished sentence" check uses `silence.unfinished_endings`. It runs in the browser (TDD §6.2), so it is tested in vitest in P7.
- No real-provider or `pg` test ran (by design today).
