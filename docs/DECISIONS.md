# Decisions

Append-only. Never edit or delete an entry; add a new one that supersedes it.
Each entry gives the date, phase, context, decision, alternatives and source.

---

## D-001: Python 3.12, uv workspace, precedence rule

- **Date:** 2026-11-26
- **Phase:** P0
- **Context:** The machine has Python 3.14 installed. The TDD's Docker image is `python:3.12-slim` (TDD §12). The repo holds two Python parts: the engine (`intvia`) and the API.
- **Decision:**
  - Python **3.12 only**, pinned in `.python-version`. uv downloads a managed 3.12; the system 3.14 is never used.
  - One **uv workspace** (root `pyproject.toml`, `uv.lock` committed), with two members:
    - `engine/`: the installable package `intvia`;
    - `api/`: a non-package member (`[tool.uv] package = false`). TDD §2 puts `main.py` straight in `api/` and runs `uvicorn api.main:app`, so `api` is imported from the repo root (pytest `pythonpath = ["."]`) and not built as a wheel.
  - **Precedence:** TECHNICAL_DESIGN.md wins on how, PRD.md wins on what; BUILD_PROMPT.md follows both. The PNG wins on visuals; UI_PAGE_PROMPTS.md (when added) wins on page content, states and behaviour.
- **Alternatives:**
  - A `src/` layout for `api` would need a different import path than TDD §12's `api.main:app`.
  - Separate venvs per package would mean two lockfiles and two CI setups.
- **Source:** TDD §2, §12; master plan §7 (answers of 2026-11-26).

## D-002: `.env.example` carries no values; defaults live in `Settings`

- **Date:** 2026-11-26
- **Phase:** P0
- **Context:** TDD §12's `.env.example` shows values (model ids, `PORT=10000`, and so on). The P0 brief asks for the same keys **with no values**.
- **Decision:**
  - Every value in `.env.example` is empty.
  - The non-secret defaults from TDD §12 are field defaults in `intvia.config.loader.Settings`, so an empty or missing variable means "use the TDD default".
  - Secrets default to `None` and are checked only when a feature calls `require(...)`.
- **Alternatives:** Copy TDD §12 verbatim. That risks a filled-in `.env.example` drifting into a real `.env` with placeholder secrets.
- **Source:** TDD §12; P0 plan §5.

## D-003: `TEST_DATABASE_URL` added to `.env.example` (deviation from TDD §12)

- **Date:** 2026-11-26
- **Phase:** P0
- **Context:** `pg`-marked tests need a database that is never the Neon `main` branch. TDD §12 has no variable for this.
- **Decision:** `.env.example` gets `TEST_DATABASE_URL=` under the comment `# Tests (Neon dev branch; never main)`. Added for convenience. It is read only by the test suite (root `conftest.py` and `pg` tests), never by app code.
- **Alternatives:** Document it only in SETUP-ACCOUNTS and set it in the shell.
- **Source:** User answer to P0 open question 1 (2026-11-26).

## D-004: P2 pure-logic assumptions

- **Date:** 2026-11-26
- **Phase:** P2
- **Context:** TDD §3.4–3.12 leaves some interfaces and edge cases open. P2 was built unattended, so each gap got the option closest to the TDD, marked [ASSUMPTION]. Full table with reasons: `docs/plan/P2-pure-logic.md` §6 and `docs/plan/P2-REPORT.md` §3.
- **Decision:**
  - A-1: `choose_move(ctx, event, cfg, level)` takes a `PolicyContext` and an `AnswerOutcome` (intent, empty, signals) instead of graph state, so body metrics cannot reach it.
  - A-2: `choose_move` resolves every SWITCH through `timing.next_topic` and returns SWITCH (with `extend`/`revisit`) or WRAP.
  - A-3: after `extend_agenda`, `switch_topic()` re-runs selection with `allow_extend=False`.
  - A-4: warm-up = `current_topic is None`; rows R and 0–4 apply; any other answer → SWITCH to the first topic (kind `question`).
  - A-5: WRAP (rule 1, End, or a SWITCH that ends in WRAP) closes the current topic with the normal outcome rule.
  - A-6: `next_topic` returns WRAP when `remaining − 120 ≤ 0`.
  - A-7: topic choice = largest section deficit, then lowest priority number, then agenda order; main block = 1500 s from `policy.yaml`.
  - A-8: K with no key points drops coverage and renormalises the other two weights.
  - A-9: fluency duration = last segment end − first segment start; latency with no `first_speech_ts` uses `typed_default_L`.
  - A-10: no-answer signals are all 0.
  - A-11: `default_agenda()` moves to P3.
  - A-12: mean P is rounded to 9 decimals before the 0.70/0.55 comparisons.
  - A-13: overall rounds half up; nothing rated → 0, "Needs practice".
  - A-14: body tips: fixed rule order, padded to 2 neutral tips, capped at 3; look-aways ≥ 2/min and tense share > 30% trigger tips; zero frames → "Face not visible…".
  - A-15: rule 2 (third silence) folds P = 0 into the topic score inside the policy; the node feeds P = 0 to the difficulty controller when `decision.no_answer` is set.
  - A-16: `turns` and `scored` are incremented by `signals.record_scored` (scored answers and no-answers); clarifications change neither.
  - A-17: the topic cap turning a planned CHALLENGE/DEEPEN into SWITCH uses the EMA outcome rule (not `mastered`).
  - A-18: `difficulty.recent_p` keeps only the last `window` (4) values.
- **Alternatives:** Mirror the TDD's `choose_move(state, …)` signature exactly; that needs the full `InterviewState` (P3) and lets body metrics into the policy's inputs.
- **Source:** TDD §3.4–3.8, §3.12, §6.3; PRD §7.

## D-005: [PROPOSED] Stretch revisit skips the topic being left

- **Date:** 2026-11-28
- **Phase:** P2 follow-up (side branch `fix/stretch-revisit-skip-current`, unmerged; owner decides)
- **Context:** TDD §3.7 picks the highest-priority `mastered` topic for a stretch revisit. When the last pending topic is the one just mastered, that same topic is picked and re-entered at max rung at once (P2-REPORT §3).
- **Decision (proposed):** `timing.next_topic(..., leaving=current_topic)` excludes the topic being left from revisit candidates. If no other mastered topic remains, the move is WRAP.
- **Alternatives:** keep the TDD wording (on `phase/P2-pure-logic` and every branch stacked on it).
- **Source:** TDD §3.7; P2-REPORT §3.
