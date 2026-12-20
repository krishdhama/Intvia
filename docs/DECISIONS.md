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

## D-006: [ASSUMPTION] P3a schema and report-logic assumptions

- **Date:** 2026-11-28
- **Phase:** P3a (autonomous plan "P3"; built unattended). D-005 is reserved for the proposed S1 fix on `fix/stretch-revisit-skip-current`.
- **Context:** TDD §3.3, §3.10 and §3.12 leave some shapes open. Full table: `docs/plan/P3a-REPORT.md` §3.
- **Decision:**
  - B-1: `Exchange`, `WrittenTurn`, `AgendaDraft`, `Report` and `ReportNarrative` live in `intvia/records.py`, because they need `events.TurnRecord` and `events.py` already imports `schemas.py`.
  - B-2: `timing.default_agenda()`: both (≤ 4) → JD-only (≤ 4) → resume projects (≤ 2), padded to 6 with unused anchor topics; entry rung 1 for JD-only, else 2; budgets split evenly per section to match the level split exactly; anchor key on exact slug match only.
  - B-3: hook "quote or paraphrase" = at least half of the hook's 3+ letter words appear in the line.
  - B-4: praise words: great, excellent, perfect, awesome, fantastic, brilliant, impressive, well done, good job, nice answer, good answer.
  - B-5: report numbers use scored exchanges plus no-answers; skipped never; an `active` topic at report time is closed by the EMA rule.
  - B-6: question rows = kinds question/follow_up/bridge; rating rounded to 2 dp.
  - B-7: narrative failure → "Narrative unavailable" justifications and empty word sections.
  - B-8: ownership is dropped for JD-only topics in the report.
  - B-9: real-provider tests use the existing `real` marker (the autonomous plan says `live`).
  - B-10: audio bytes are base64 in model JSON; the API encodes `audio_mp3_b64` itself.
- **Alternatives:** keep every model in `schemas.py` with forward references and late imports (circular-import risk); let the LLM fill report numbers (forbidden by FR-37).
- **Source:** TDD §3.2, §3.3, §3.10, §3.12; build prompt §7.8, §8.

## D-007: [ASSUMPTION] Providers, quota and current Cloudflare docs (P1)

- **Date:** 2026-11-28
- **Phase:** P1 (autonomous plan "P4"; built unattended, no API calls)
- **Context:** Workers AI docs read on 2026-11-28 differ from the TDD in places (`docs/plan/P1-REPORT.md` §3, V-1 to V-10).
- **Decision:**
  - **Deprecation flagged, defaults kept:** Cloudflare marks `@cf/qwen/qwen3-30b-a3b-fp8` and `@cf/myshell-ai/melotts` deprecated as of 2026-11-20. The TDD defaults stay; the owner chooses replacements (env vars `LLM_MODEL`, `TTS_MODEL`).
  - Qwen3 gets OpenAI-style `messages`; both output shapes (`choices` and `response`) are parsed; `response_format: json_schema` is sent and dropped on a non-quota error (Qwen3 is not on the JSON-mode list).
  - Thinking off = Qwen's `/no_think` soft switch in the system prompt, plus stripping `<think>` blocks (no API flag is documented).
  - Quota errors = any 429, or error text mentioning "neuron"/"quota".
  - C-1 to C-7 in the P1 report: one `ask_structured` helper; fakes keyed by schema title; TTS seconds at 2.5 words/s; 1,024 max tokens; migrations in `engine/intvia/db/`; probe appends `D-XXX` only with `--record`; device-check clip wording.
- **Alternatives:** switch models now (owner's call, needs a live check); a second HTTP mocking library (`respx`) instead of `httpx.MockTransport` (unneeded).
- **Source:** https://developers.cloudflare.com/workers-ai/models/qwen3-30b-a3b-fp8/, https://developers.cloudflare.com/workers-ai/models/whisper-large-v3-turbo/, https://developers.cloudflare.com/workers-ai/models/melotts/, https://developers.cloudflare.com/workers-ai/features/json-mode/, https://developers.cloudflare.com/workers-ai/get-started/rest-api/

## D-008: [ASSUMPTION] Graph and engine wiring (P3b)

- **Date:** 2026-11-29
- **Phase:** P3b (autonomous plan "P5"; built unattended)
- **Context:** TDD §3.1–3.3 leave some engine mechanics open. Full table: `docs/plan/P3b-REPORT.md` §3 (E-1 to E-12).
- **Decision:**
  - E-1: `engine.start(..., session_id=...)`: the caller makes the UUID4 (required keyword).
  - E-2: a `report_gate` interrupt after the closing turn lets `send` return at once; the report runs on the engine's executor.
  - E-3/E-4: REPEAT re-emits the open question; nudges, repeats and mid-answer records never open a new exchange.
  - E-5: topic time is added when an exchange closes, before the policy (so the topic cap sees it).
  - E-6: new fixed line `lines.fallback_switch` in `policy.yaml` for a switch with no calibration anchor.
  - E-7: `running_summary` is built in code, no extra LLM call. E-8: an empty transcript is `dont_know` with no LLM call. E-9: the policy's rung and the controller's difficulty override the LLM's.
  - E-10: LangGraph checkpoint decoding uses an explicit allowlist of Intvia's models.
  - E-11: `parse_inputs` provider failure → `provider_unavailable`; every other node uses its safe default.
  - E-12: CLI reports go to `reports/` (git-ignored).
- **Alternatives:** a generated id returned in a tuple (breaks the TDD's `Turn` return); running `generate_report` synchronously inside `send` (the closing line would wait up to 60 s).
- **Source:** TDD §3.1–3.3, §3.10; LangGraph 1.2 checkpoint serde warning.

## D-009: [ASSUMPTION] HTTP API details (P5)

- **Date:** 2026-11-29
- **Phase:** P5 (autonomous plan "P6"; built unattended)
- **Context:** TDD §5, §7, §8 leave some API mechanics open. Full table: `docs/plan/P5-REPORT.md` §3 (F-1 to F-10).
- **Decision:**
  - F-1: quota usage is attributed to a session through a `ContextVar` set around every engine call.
  - F-2: with no `IP_HASH_SALT`, a random per-process salt is used.
  - F-3: `GET /report` adds `created_at` and `expires_at` to the `Report`.
  - F-4: `POST /sessions` checks fields, then size, then magic bytes, then per-IP limits, then quota.
  - F-5: framework validation errors map to `invalid_event` so every error uses the envelope. F-6: multipart `rung`/`seconds` are converted to numbers.
  - F-7: the Docker build context is the repo root (`render.yaml dockerContext: .`), since the image needs `engine/` as well as `api/`.
  - F-8: quota counters older than 7 days are pruned by the cleanup job.
  - F-9: one shared autocommit Postgres connection (shortcut; pool later). F-10: CORS from `ALLOWED_ORIGINS`, default localhost + a Pages placeholder.
- **Alternatives:** per-session provider instances for metering (more objects per request); Render root directory `api/` (the image could not see the engine).
- **Source:** TDD §5, §7, §8, §9, §12; master plan §6.3.

## D-010: [ASSUMPTION] Offline simulator; no tuning on fakes (P4)

- **Date:** 2026-11-29
- **Phase:** P4 (autonomous plan "P7"; built unattended, tier 1 only)
- **Context:** TDD §10 personas and checks, run offline with a scripted candidate. Full results: `docs/plan/P4-REPORT.md`.
- **Decision:**
  - H-1: personas use a linear skill model; answer quality is passed to the fake analyzer through a transcript marker.
  - H-2: simulated time = answer length (≤ 180 s) + 6 s overhead per answer; think time or 12 s per silence step.
  - H-3: offline, "mean P settles" passes in the 0.55–0.70 band or with difficulty pinned at the band edge; the success-rate band is gated only on real runs; "ends by 30:00" allows a running answer to finish by 32:00.
  - **No `policy.yaml` change.** Findings G-1 (nervous candidates can't be DEEPENed at sde1/sde2 with the brief's P weights and `strong_p`) and G-2 (a silent candidate's interview ends at ~12 min) are left for the owner.
- **Alternatives:** lower `strong_p` to 0.70 or DEEPEN on K alone (changes brief-fixed numbers on fake evidence).
- **Source:** TDD §3.4, §3.6, §3.7, §10; build prompt §9.

## D-011: [ASSUMPTION] Frontend built from the design PNG without UI_PAGE_PROMPTS.md (P6)

- **Date:** 2026-11-29
- **Phase:** P6 (autonomous plan "P8"; built unattended, mock data)
- **Context:** `UI_PAGE_PROMPTS.md` is not in the repo. The owner said to build from `docs/ui/design-system.png` (4 page mockups). D-005 to D-010 are on the engine branches.
- **Decision:**
  - PNG pages 01–04 follow the mockup; the other pages use its style with `SITEMAP.md` content. Where the PNG and the docs differ, the docs win (`docs/plan/P6-REPORT.md` §3).
  - U-1: a 40-line router instead of React Router (no new dependency). U-2: system font stacks headed by Source Serif 4 / Inter. U-3: API types hand-written from TDD §5 until `docs/openapi.json` is merged.
  - Colour tokens `success` and `danger` are darkened from the PNG for text (AA), checked by a vitest contrast test.
- **Alternatives:** stop until `UI_PAGE_PROMPTS.md` exists (master plan risk 11); add React Router and @fontsource packages (declined by the owner this session).
- **Source:** `docs/ui/design-system.png`; SITEMAP §2–§3; TDD §6; master plan §3.

## D-012: Replace retired Cloudflare models; turn thinking off with `enable_thinking` (2026-11-30)

- **Context:** live check L-1 returned HTTP 410 for `@cf/qwen/qwen3-30b-a3b-fp8` and `@cf/myshell-ai/melotts` (retired, as D-007 warned). Whisper large-v3-turbo still works.
- **Decision:**
  - LLM default → `@cf/google/gemma-4-26b-a4b-it` (mixture-of-experts, ~4B active). TTS default → `@cf/deepgram/aura-2-en` (request body `{text}`, returns audio/mpeg).
  - Thinking off via `chat_template_kwargs: {enable_thinking: false}`; the Qwen `/no_think` suffix is removed. `reasoning_effort` and `reasoning.effort` had no effect.
  - Root `conftest.py` makes non-`real` tests ignore `.env`: with a filled `.env`, the "no keys" script tests had run the real smoke, latency probe and clip scripts and spent the daily quota.
- **Measured (8 paired calls, short prompt):** thinking on p50 7.93 s, 336 output tokens; off p50 1.11 s, 14 output tokens. Smoke after the switch: llm 1.84 s, tts 3.78 s, stt 1.02 s.
- **Open:** full turn at real prompt size took 42.0 s and 30.2 s (2 runs, 3rd timed out in STT) against NFR-01's 6 s; per-stage breakdown pending (quota ran out). `policy.yaml` neuron rates are still the Qwen/MeloTTS ones: re-measure.
- **Source:** Cloudflare `ai/models/search` for this account, 2026-11-30.
