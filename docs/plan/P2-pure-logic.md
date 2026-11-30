# P2: Pure logic (no LLM)

| | |
|---|---|
| Status | Pre-approved 2026-11-26 (built unattended; plan and report reviewed together) |
| Date | 2026-11-26 |
| Branch | `phase/P2-pure-logic` off `phase/P0-repo-tooling` |
| Goal | Every interview decision as pure, config-driven functions with 100% branch coverage |
| Delivers | FR-08, FR-09, FR-12, FR-15, FR-16, FR-18–FR-25 (rules), FR-26 (row R), FR-34, FR-37, FR-50 (selection logic), NFR-13, NFR-14 |

---

## 1. Scope

**In**
- `config/policy.yaml` and `config/levels.yaml`, copied verbatim from TDD §3.9 (v1.1), with Pydantic models, a loader and validation.
- `logic/`:
  - `signals.py`: K, A, S, F, L, C, P; typed defaults; no-answer; topic EMA.
  - `difficulty.py`: mean-P controller with cooldown and clamping.
  - `silence.py`: think time, `build_plan`, the nudge line for each rung.
  - `timing.py`: remaining time, phases, `next_topic` (agenda-extension trigger, stretch revisit, section deficit).
  - `policy.py`: rows R and 0–11, topic cap, sde2 ceiling, rule 6's 2-scored-answer guard, the C1 extend/revisit flags, outcomes on leaving a topic.
  - `scoring.py`: communication rating, difficulty weights, dimension means, renormalisation, overall, label.
  - `body.py`: per-answer metrics aggregated for the report, or the reason they're omitted.
- Only the schemas these functions need: `events.py` (Level, Move, TurnKind, speech timeline, Silence/Control/Answer events, SilencePlan) and `schemas.py` (Intent, Ratings, Evidence, AnswerAnalysis, Signals, Topic, TopicState, BodyMetrics, BodyLanguage).

**Out**
- LLM calls, I/O beyond reading the two YAML files, LangGraph, nodes, `InterviewState`, `Turn`/`TurnRecord`.
- `Report` and its derived sections (topic map, skill coverage, confidence series): P3.
- `timing.default_agenda()`: P3 (see §6, A-11).

---

## 2. Files

```
engine/intvia/
  events.py                 TDD §3.1 types used by logic
  schemas.py                TDD §3.3 types used by logic + BodyMetrics/BodyLanguage (§6.3)
  config/
    policy.yaml             verbatim TDD §3.9
    levels.yaml             verbatim TDD §3.9
    models.py               PolicyConfig, LevelsConfig (extra="forbid") + validators
    loader.py               + load_policy(), load_levels()
  logic/
    __init__.py
    signals.py  difficulty.py  silence.py  timing.py  policy.py  scoring.py  body.py
engine/tests/
  conftest.py               policy/levels fixtures, small builders
  test_config.py  test_signals.py  test_difficulty.py  test_silence.py  test_timing.py
  test_policy_rows.py  test_policy_switch.py  test_scoring.py  test_body.py
  test_no_body_in_routing.py
```

New dependencies: `pyyaml` (engine) and `types-PyYAML` (dev).

---

## 3. Ordered tasks (one commit each)

1. Plan (this file).
2. `chore(config)`: YAML files, models, loader, validation tests.
3. `feat(logic)`: events/schemas + signals + tests.
4. `feat(logic)`: difficulty + silence + tests.
5. `feat(logic)`: timing (`next_topic`) + tests.
6. `feat(logic)`: policy + tests (rows, switch, C3, signature test).
7. `feat(logic)`: scoring + body + tests.
8. `docs(plan)`: P2 report, plus DECISIONS entries for every [ASSUMPTION].

---

## 4. Test plan

| Area | Tests |
|---|---|
| Config | The real YAML files load. Rejected: weights not summing to 1, an unknown key, band outside 1–5 or reversed, split not summing to 1, an anchor missing a level, `labels.ready ≤ almost`, a missing rubric anchor |
| Signals | Every formula with hand-computed numbers; typed defaults (no timeline; typed timeline with no segments → F default, L computed); no key points; filler counting (multi-word, word boundaries); no-answer signals; EMA first vs later |
| Difficulty | Start mid-band for each level; raise; lower; hold inside 0.55–0.70; fewer than 4 answers; cooldown blocks a second change; clamp at both band edges; window trimming |
| Silence | Think time for difficulty 1–5 (8/10/12/14/16) plus the cap; plan fields; nudge line per rung (table) |
| Timing | Remaining time before/after `begin`; every phase; `next_topic`: extend trigger (each condition false once), `allow_extend=False`, revisit (priority, tie, once only, disabled), wrap, no time left, budget fit vs trim, section deficit, priority and agenda-order ties |
| Policy | **Table-driven, one row per rule** (R, 0 ×3, 1, 2, 3 ×2, 4 ×2, 5, 6 ×2, 7, 8, 9, 9-sde2, 10, 11, 11-overflow); topic cap on turns and on time; warm-up; leaving-topic outcomes; SWITCH → extend / revisit / wrap; **C3**: first scored answer K = 0.2, C = 0.8 → CHALLENGE (not SWITCH); inputs never mutated |
| No body in routing | Walks every parameter type of every public function in `policy.py` and `difficulty.py`, recursing into Pydantic fields: no `BodyMetrics` type and no name containing `body` |
| Scoring | Weights, renormalisation without ownership, no-answer rated 1, skipped excluded, labels at 80/60 edges, rounding; expected numbers worked out by hand in comments |
| Body | Camera off; face missing; zero frames; aggregation weighted by frames; head/posture bands; expression shares; tips (2–3) |

---

## 5. Definition of done

- `uv run pytest`: all pass. `uv run coverage report --include="engine/intvia/logic/*" --fail-under=100` passes (branch coverage).
- `uv run mypy engine api` (strict) and `uv run ruff check .` / `ruff format --check .` are clean. `pre-commit run --all-files` passes.
- No file over ~300 lines.
- Every [ASSUMPTION] is logged in `docs/DECISIONS.md` and listed in `P2-REPORT.md`.

---

## 6. Assumptions (decided now, logged as D-004)

| # | Assumption | Why |
|---|---|---|
| A-1 | `choose_move(ctx, event, cfg, level)` takes a small `PolicyContext` (level, remaining_s, current_topic, agenda, topic_states, extensions_done) and an `AnswerOutcome` (intent, empty, signals) instead of the TDD's `(state, event, signals, analysis, now, cfg)` | Keeps logic independent of graph state, and an answer's body metrics physically cannot reach the policy (FR-34). P3 builds the context from state |
| A-2 | `choose_move` also picks the next topic on SWITCH (via `timing.next_topic`) and returns the final move: SWITCH (maybe `extend`/`revisit`) or WRAP | TDD §3.6 "Every SWITCH: 1. picks the next topic … only if neither is possible does the move become WRAP" |
| A-3 | After `extend_agenda`, the node calls `policy.switch_topic(..., allow_extend=False)` | Otherwise an extension that adds 2 topics (pending = 2 ≤ 2) would trigger another extension at once |
| A-4 | The warm-up is the state with `current_topic = None`. There, rules R, 0–4 apply as usual; any other answer → SWITCH to the first topic, turn kind `question` | TDD §3.6 "Warm-up" |
| A-5 | Rule 1 WRAP, `end` and a SWITCH that ends in WRAP all close the current topic with the normal outcome rule | Every visited topic needs an outcome in the report |
| A-6 | `next_topic` returns WRAP when `available ≤ 0` (a Skip pressed with ≤ 2 min left reaches it before rule 1) | No time for a new topic |
| A-7 | Section choice: the `fit` topic with the largest section deficit, then the lowest priority number, then agenda order. Main block = `duration − warmup_end − wrap_remaining` = 1500 s | TDD §3.7 steps 5–6, written as one ordering |
| A-8 | K with no key points: coverage is dropped and the other two weights renormalised | The template fallback LATERAL has no key points |
| A-9 | Fluency: answer duration = last segment end − first segment start; `fpm = fillers / (duration / 60)`, 0 if duration is 0. Latency with no `first_speech_ts` uses `typed_default_L` | TDD gives the formula, not these edge cases |
| A-10 | No-answer signals: all seven are 0 | TDD §3.4 states K = C = P = 0 only |
| A-11 | `default_agenda()` moves to P3 | Not in the P2 scope list; it needs `FitAnalysis`, which P3 defines |
| A-12 | Mean P is rounded to 9 decimals before comparing with 0.70/0.55 | Float sums like 0.7×4 must not flip a boundary |
| A-13 | Overall score rounds half up; with no rated answers, overall = 0 and label "Needs practice" | Python's `round` is banker's rounding |
| A-14 | Body tips: rules in a fixed order (eye contact < 50%, look-aways, head movement high, posture frequent, tense > 30%), padded to 2 with neutral tips, capped at 3. Zero frames → "Face not visible for most of the interview" | PRD §8 asks for 2–3 tips; the TDD gives one example |
