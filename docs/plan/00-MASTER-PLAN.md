# Intvia: Master Plan

| | |
|---|---|
| Status | Approved 2026-11-26 (answers in §7) |
| Date | 2026-11-25, updated 2026-11-26 |
| Sources | `docs/PRD.md` v1.1 (what), `docs/TECHNICAL_DESIGN.md` v1.1 (how), `docs/SITEMAP.md` v1.1, `docs/BUILD_PROMPT.md` v1.1, `docs/ui/design-system.png` (visual tokens) |
| Precedence | TDD wins on *how*; PRD wins on *what*; BUILD_PROMPT follows both; the PNG wins on visuals; UI_PAGE_PROMPTS.md (when added) wins on page content, states and behaviour |

Every phase follows the same loop: **PLAN** (`docs/plan/PXX-<name>.md`) → my "approved" → **BUILD** on `phase/PXX-<name>` → **REPORT** (`docs/plan/PXX-REPORT.md`) + local commit → wait for "next". Phase branches (`phase/*`) may be pushed so CI runs. Nothing is pushed to `main` or merged without an explicit go-ahead.

---

## 1. Phases

The requested order is kept. It already follows the docs' rule that the engine is built and proven before any UI. There is one clarification: P4 (simulator) needs real LLM calls, and its neuron cost is a scheduling risk (§5, Q3).

| Phase | Goal (one sentence) | Delivers | Depends on | Size | Exit criteria |
|---|---|---|---|---|---|
| **P0 Repo and tooling** | A monorepo that lints, type-checks, tests and runs CI from the first commit. | NFR-14 (tooling half), NFR-08 (secrets handling), NFR-13 (env-var layout) | — | S | `uv run ruff check .`, `uv run mypy --strict engine api`, `uv run pytest` pass on an empty skeleton; pre-commit runs; GitHub Actions is green on the branch; `.env.example` matches TDD §12; README rewritten in UTF-8; `docs/SETUP-ACCOUNTS.md` written; `docs/DECISIONS.md` D-001 |
| **P1 Providers and probes (M0)** | Talk to every model through swappable providers and measure latency and the audio format before building on them. | NFR-13 (one env var per model), NFR-11 (timeout, retries, backoff), NFR-01 (measured, not yet met), FR-47 groundwork (provider error types) | P0; Workers AI token | M | Smoke scripts get replies from Qwen3, Whisper and MeloTTS; `latency_probe.py` p50/p95 over 10 runs recorded in `docs/DECISIONS.md`, with options written down if p50 > 6 s; Whisper accepts/rejects `audio/webm;codecs=opus` recorded (fallback format chosen if needed); fakes pass the same protocol tests; no network in unit tests |
| **P2 Pure logic (no LLM)** | Every interview decision as pure, config-driven functions with 100% branch coverage. | FR-08, FR-09, FR-12, FR-15, FR-16, FR-18, FR-19, FR-20, FR-21, FR-22, FR-23, FR-24, FR-25 (rules), FR-26 (row R), FR-34, FR-37, FR-50 (selection logic), NFR-13, NFR-14 | P0 | L | `policy.yaml`/`levels.yaml` load and validate (TDD §3.9 verbatim); `logic/` signals, policy, difficulty, silence, timing, scoring, body at **100% branch coverage**; required C3 test (K=0.2, C=0.8 on a first answer → CHALLENGE) passes; a signature test proves no body input reaches policy/difficulty |
| **P3 Engine and graph (M1)** | A full interview runs end to end in a terminal, with state checkpointed in Postgres. | FR-07, FR-10, FR-11, FR-13, FR-14, FR-17, FR-30 (engine), FR-32, FR-36, FR-38 (Report schema), FR-42 (engine purge), FR-47 (engine STT/TTS fallback), FR-50 (`extend_agenda`), FR-53 (`domain_check`), NFR-11 | P1, P2; Neon project (`dev` branch) | L | Synthetic samples written (Q5); CLI interview at each level (`/silence`, `/repeat`, `/skip`, `/end`) produces a valid `Report` with fakes and once with real providers; every node's failure path tested (re-ask → default, TTS null, STT fallback, hook validation, empty extension → stretch revisit, `unsupported_role`); test proves no audio bytes in any checkpoint; `engine.begin/status/delete` work |
| **P4 Simulator and tuning (M2)** | Prove the interviewer behaves well across candidate types and tune `policy.yaml` until it does. | PRD §3.3 calibration and scoring-consistency metrics; validates FR-10, FR-18–FR-23, FR-25, FR-36, FR-50 | P3 | M–L | Tier 1 (scripted) covers every policy behaviour in CI; record/replay of LLM calls works; tier 3 (full) run for sign-off — 6 personas × 3 levels: every check in TDD §10 green (silent nudged → moved on; strong reaches rung ≥ 3 on 2 topics and is still interviewed at minute 27; ≥ 1 CHALLENGE for confidently-wrong; success rate 50–75%; no repeated concept; ends by 30:00; level judge ≥ 80%); golden set ±1 on every dimension; every tuning change logged in DECISIONS.md |
| **P5 FastAPI layer** | A thin, secure HTTP wrapper with storage, limits, quota and cleanup. | FR-02/FR-03/FR-49 (server validation), FR-39 (202 → report), FR-43, FR-44 (endpoint), FR-45 (resume window), FR-46, FR-48, FR-52 (partial report), NFR-03/NFR-04 (server timing), NFR-06, NFR-07, NFR-08 | P3 | M | Every endpoint, status and error code in TDD §5 tested with `TestClient` + fakes; migrations create §7 tables idempotently; per-IP limits, quota guard (with active-session reserve), resume window, partial-or-expire and delete tested; security tests (magic bytes, oversize, injected instructions, no key points in responses, no transcript in logs) pass; CORS allow-list tested |
| **P6 Frontend foundation** | The design system and every page up to the interview room, wired to the real API. | FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07 (UI), FR-46 (UI), FR-48 (UI), FR-53 (UI), NFR-05, NFR-09 (these pages), NFR-10 | P5; `docs/UI_PAGE_PROMPTS.md` (stop and ask if missing) | M | Tokens/components match `design-system.png`; Landing, Setup, Consent, Device check, Preparing, About, Privacy, 404 and every listed state work at 1366×768, 1440×900 and 1536×864; keyboard-only walkthrough passes; vitest green; screenshots beside PNG references in the report |
| **P7 Interview room and audio (M3)** | A full 30-minute spoken interview works locally in the browser. | FR-12 (hard stop), FR-25–FR-31, FR-45 (client resume), FR-47 (client fallbacks), FR-49 (3-min cap), FR-51, NFR-01, NFR-02, NFR-03, NFR-09 (room) | P6 | L | Reducer, end-of-turn check, silence timers and timeline builder covered by vitest; on-device speech used only with `processLocally`, pause-only path otherwise; a real 30-min spoken interview completes with p50 turn latency ≤ 6 s and real neuron usage recorded; typed fallback, barge-in, reload-resume and hard stop verified |
| **P8 Body language (M4)** | Webcam metrics measured in the browser and shown in the report, never uploaded. | FR-33, FR-35, FR-41, NFR-12 | P7 | M | Per-answer `body_metrics` payload (numbers only) sent; adaptive fps steps 5 → 3 → off under throttled CPU with no voice-capture gaps; camera-denied and face-missing paths omit the section with the reason; network inspection shows no image/video data |
| **P9 Report page and PDF (M5)** | A polished report page that prints cleanly to A4. | FR-38 (page), FR-39 (UI polling), FR-40, FR-44 (UI), FR-52 (UI "ended early"), NFR-04 (client) | P8 | M | All 10 sections render from `Report` JSON; confidence line as inline SVG with nudge markers; A4 print with no cut-off sections; deleted (404) and generating (202) states; delete flow returns to `/` |
| **P10 Hardening and deploy (M6)** | Public v1 on free hosting with every failure path tested. | NFR-05 (verified), NFR-10 (matrix), all FRs regression-tested end to end | P9; Render, Neon and Cloudflare accounts | M | Playwright e2e with fake media: landing → report, mic denied, camera denied, refresh mid-interview, quota exhausted, 24-h expiry (clock injected); deployed to Render + Neon + Cloudflare Pages; `X-Forwarded-For` assumption verified; latency report from logs; user-test checklist ready (3 users finish unaided) |

---

## 2. Requirement coverage

"Delivers" is the phase that implements the requirement. "Also" lists phases that extend or verify it. Nothing is unassigned.

### Functional requirements

| FR | Title | Delivers | Also |
|---|---|---|---|
| FR-01 | Wake-up and quota notice | P6 | P5 (`/health`), P10 |
| FR-02 | Resume upload | P5 (server) | P6 (client) |
| FR-03 | JD input | P5 (server) | P6 (client) |
| FR-04 | Level picker | P6 | P2 (`levels.yaml`) |
| FR-05 | Consent | P6 | — |
| FR-06 | Device check | P6 | P7 (voice test clip) |
| FR-07 | Interview preparation | P3 | P5, P6 |
| FR-08 | Level profiles | P2 | P4 |
| FR-09 | Depth ladder | P2 | P4 |
| FR-10 | Calibration anchors | P3 | P4 (level judge) |
| FR-11 | Topic agenda | P3 | P2 (`default_agenda`) |
| FR-12 | Phases and clock | P2 | P3, P7 (hard stop) |
| FR-13 | Built from the last answer | P3 | P4 |
| FR-14 | Question form, no repeats | P3 | P4 |
| FR-15 | Per-answer scores | P2 | P3, P7 (timeline) |
| FR-16 | Deterministic moves | P2 | — |
| FR-17 | Clarification without the answer | P3 | P2 (rule 4) |
| FR-18 | Help when stuck, then switch | P2 | P4 |
| FR-19 | Pushback when confidently wrong | P2 | P4 |
| FR-20 | Deeper when strong | P2 | P4 |
| FR-21 | Probe / lateral | P2 | P4 |
| FR-22 | Topic limits and bridges | P2 | P3 (bridge line) |
| FR-23 | Difficulty controller | P2 | P4 |
| FR-24 | Silence plan per question | P2 | P3 |
| FR-25 | Silence ladder | P2 (rules) | P7 (timers) |
| FR-26 | Pauses during an answer | P7 | P2 (row R) |
| FR-27 | Long-answer cut-off | P7 | — |
| FR-28 | Barge-in | P7 | — |
| FR-29 | Acknowledgements | P7 | P3 (`gen_clips.py`) |
| FR-30 | Repeat, Skip, End | P3 (engine) | P7 (buttons) |
| FR-31 | Room display | P7 | — |
| FR-32 | Persona and role integrity | P3 | P5 (security tests) |
| FR-33 | In-browser analysis | P8 | — |
| FR-34 | Body metrics never route | P2 | — |
| FR-35 | Camera unavailable | P8 | P2 (`body.py`), P6 (warning) |
| FR-36 | Evidence-based ratings | P3 | P4 (golden set) |
| FR-37 | Overall score in code | P2 | — |
| FR-38 | Report contents | P3 (schema) | P9 (page) |
| FR-39 | Report delivery | P5 | P9 |
| FR-40 | PDF download | P9 | — |
| FR-41 | Video stays in browser | P8 | P5 (no image fields) |
| FR-42 | Deletion at report time | P3 | P5 |
| FR-43 | 24-hour retention | P5 | P9 (deleted notice) |
| FR-44 | Delete on request | P5 | P9 (button) |
| FR-45 | Resume after disconnect | P5 (server) | P7 (client) |
| FR-46 | Daily quota guard | P5 | P6 |
| FR-47 | Speech fallback | P3 (engine) | P7 (client) |
| FR-48 | Per-IP limits | P5 | P6 (messages), P10 (XFF check) |
| FR-49 | Answer size cap | P5 (server) | P7 (recorder) |
| FR-50 | No early end for strong candidates | P2 (selection) + P3 (`extend_agenda`) | P4 (minute-27 check) |
| FR-51 | Typed answer fallback | P7 | P2 (typed F default) |
| FR-52 | Partial report | P5 | P9 ("ended early") |
| FR-53 | Software roles only | P3 | P5, P6 |

### Non-functional requirements

| NFR | Topic | Delivers | Also |
|---|---|---|---|
| NFR-01 | Turn latency p50 ≤ 6 s, p95 ≤ 10 s | P7 (measured on a real interview) | P1 (probe), P10 (latency report) |
| NFR-02 | Acknowledgement ≤ 300 ms | P7 | P10 (e2e timing) |
| NFR-03 | Nudge/repeat ≤ 1 s | P5 (server timing) | P3 (no LLM path), P7 |
| NFR-04 | Prep ≤ 20 s, report ≤ 60 s | P5 | P3, P9 |
| NFR-05 | Cold start UI | P6 | P10 (manual after idle) |
| NFR-06 | $0, neuron budget | P5 (quota) | P1 (accounting), P7 (real usage) |
| NFR-07 | Privacy / logging allow-list | P5 | P3 (engine logs), P7 (on-device speech) |
| NFR-08 | Security | P5 | P0 (secrets), P10 |
| NFR-09 | Accessibility | P6 | P7, P9 |
| NFR-10 | Browser support | P6 | P10 (matrix) |
| NFR-11 | LLM reliability, Postgres checkpoints | P3 | P1 (retries/timeout) |
| NFR-12 | Body analysis never hurts voice | P8 | — |
| NFR-13 | Config-driven, one env var per model | P2 | P1 |
| NFR-14 | 100% branch coverage, strict typing, ≤ ~300-line files | P2 | P0 (CI gates), every phase |

---

## 3. Design system tokens (from `docs/ui/design-system.png`)

These hex values are read by eye from the mockup. P6 will sample exact values from the PNG and record them in `frontend/src/styles/tokens.css`.

| Token | Value (approx.) | Seen on |
|---|---|---|
| `brand` (deep forest green) | `#1E4636` | Logo, headings, section pills ("01"), serif titles |
| `primary` (action blue) | `#2447D6` | "Start a mock interview", "Continue", radio checked, links ("browse") |
| `page-bg` (pale grey-green) | `#EEF2EF` | Page background behind cards |
| `surface` | `#FFFFFF` (slightly warm `#FAFBFA`) | Cards, header bar |
| `border` | `#DDE3DF`, 1 px | Cards, inputs, level cards, secondary button |
| `text` / `text-muted` | `#1B2420` / `#5B6660` | Body / helper text, placeholders |
| `success-soft` / `success` | `#E5F0E4` / `#5FAE6E` | "Listening…" pill, mic button, score bars |
| `danger` | `#D64545` | End-interview button |
| `waveform` | `primary` blue | Interviewer waveform |
| `selected-card` | 1.5 px `primary` border + `#F3F6FF` fill | Selected level card |

| Aspect | Spec |
|---|---|
| Typography | Headings: a high-contrast transitional serif (H1 ~44–48 px landing, ~28–32 px page titles). Body/UI: a neutral grotesque sans, 13–15 px. Proposed open fonts: **Source Serif 4** + **Inter**, self-hosted (decided in P6) |
| Radius | Cards ~10–12 px; buttons and inputs ~6 px; pills fully rounded |
| Elevation | Very soft shadow on cards; mostly flat with borders |
| Spacing | 8 px grid; generous whitespace; laptop-first 1440×900 |
| Layout | Top bar (logo left; "How it works", "Privacy" right); Setup uses a left vertical stepper (Setup → Interview → Report); the interview room is "focus mode" (logo + countdown only); the report uses a two-column card grid |
| Iconography | Thin line icons (mic, upload, layers, bars, book, target) |
| Imagery | Muted line illustration (laptop + plant) on the landing page only |

**Where the PNG differs from the docs (the docs win on behaviour and copy; listed again in P6, P7 and P9):**
- Setup says "PDF only": FR-02 accepts PDF **and** DOCX.
- The JD counter shows "0 / 2,000": FR-03 needs a minimum of 200 characters with a remaining count. No maximum is specified.
- The Intern level is preselected: FR-04 says no default.
- The interview room shows Mic / Camera / End: FR-30/FR-31 need Repeat, Skip, End, a live caption, self-view, countdown and "Type instead" (FR-51). The PNG's style is kept and the missing controls are added.
- Report dimensions ("System design", "Coding concepts") and the score "82" are placeholder data: the real five dimensions come from FR-37. Placeholder data is never copied into code.
- "Download report" vs "Download as PDF" (FR-40): the docs' label is used.

---

## 4. Cross-cutting rules

- **Branches.** Each phase gets `phase/PXX-<name>` (e.g. `phase/P3-engine`) off `main` (`docs/v1.1` is merged, Q1). Phase branches may be pushed for CI (Q6). Never push to `main` or merge without your go-ahead.
- **Commits.** Conventional Commits (`feat(engine): …`, `test(logic): …`, `docs(plan): …`, `chore(ci): …`), small and test-passing, each ending with the `Co-Authored-By` attribution line.
- **Secrets.** Never committed. `.env` is git-ignored and `.env.example` has no values. Local secrets live in `.env`, Render secrets in its dashboard, CI uses GitHub Actions secrets only for jobs that need real providers (none by default). Pre-commit runs `detect-private-key` and blocks `.env` files. The logger is an allow-list (TDD §11).
- **Dependencies.** Only the TDD's stack. Anything else, or anything needing an account or card, is asked about first.
- **Python.** 3.12 only: `uv python install 3.12`, `uv venv --python 3.12`. The system 3.14 is never used.
- **Tests.** No network in unit tests (provider fakes). Unit and engine tests use no database (`InMemorySaver`, fakes). Tests that need Postgres are marked `pg`: locally they use `TEST_DATABASE_URL` (Neon `dev` branch), in CI a `postgres:16` service container; skipped when the variable is unset. Tests never touch the Neon `main` branch (Q2). Real-provider scripts live in `engine/scripts/` and never run in CI.
- **`docs/DECISIONS.md`.** Append-only. Entries are numbered `D-001…` with: date, phase, context, decision, alternatives, source link (for external facts). It records every deviation from the docs, every tuning change in P4, every probe result, and every case where current library or Cloudflare docs overrode the TDD.
- **File size.** No file over ~300 lines; split before it grows.

---

## 5. Top risks and when each is tested

| # | Risk | Tested in | Mitigation if it bites |
|---|---|---|---|
| 1 | Two LLM calls + STT + TTS push turn latency over 6 s | **P1** (`latency_probe.py`), confirmed in P7 | Trim context, shorter outputs, smaller model for `write_turn`, skip voicing the rephrase until needed |
| 2 | Whisper rejects `audio/webm;codecs=opus` | **P1** | Ogg/Opus, else 16 kHz WAV via AudioWorklet with a 6 MB cap (TDD §12) |
| 3 | Qwen3 on Workers AI lacks reliable JSON mode, or leaves the free plan | **P1** | Schema-in-prompt + validate + re-ask; swap model via `LLM_MODEL`/`LLM_PROVIDER` |
| 4 | **Simulator neuron cost:** 18 persona×level runs at ~1,700 neurons each (interviewer + candidate LLM, fake TTS) ≈ 30k neurons, i.e. ~3 days of free quota per full sweep, before any tuning iterations | **P4** (planned up front) | Three simulator tiers + record/replay (Q3); a second free provider for the persona is decided in P4, with your OK before any account |
| 5 | `PostgresSaver` + `interrupt()` behaviour or checkpoint size on Neon's 1 GB | **P3** | Audio kept out of state (C5); measure checkpoint bytes per interview; prune old checkpoints at report time |
| 6 | Render's 0.1 CPU / 512 MB is too slow for PDF parsing and the graph | **P5** (local profiling with limits), confirmed in **P10** | Lighter parsing, smaller payloads |
| 7 | CHALLENGE / difficulty targets not reachable with the specified thresholds | **P2** (unit) and **P4** (simulator) | Tune `policy.yaml`, log in DECISIONS.md |
| 8 | On-device Web Speech mostly unavailable (stable Edge, Firefox) | **P7** | The pause-only path and typed fallback are first-class and tested |
| 9 | MediaPipe starves the audio pipeline on slow laptops | **P8** (throttled-CPU test) | Adaptive fps, stop for the rest of the answer |
| 10 | Render's `X-Forwarded-For` shape differs from the assumption | **P10** (staging) | Adjust `limits.py` |
| 11 | `UI_PAGE_PROMPTS.md` not available by P6 | **P6 start** | Stop and ask (your rule) |

---

## 6. Conflicts and notes found while reading (resolved 2026-11-26)

1. **Precedence wording.** ✅ PRD and TDD header lines now read: "TECHNICAL_DESIGN.md wins on how, PRD.md wins on what; BUILD_PROMPT.md follows both." A change-log line was added to each.
2. **TDD §1 STT placement.** ✅ Accepted: C5 is followed (answer STT runs in `engine.send` before the graph resumes).
3. **Report `created_at`.** ✅ Accepted: P5 adds it to the `GET /report` response from `reports.created_at`, logged in DECISIONS.md.
4. **`gen_clips.py`.** ✅ Accepted: clips generated once in P3 and committed as build assets.
5. **`docs/suggestions.md`.** ✅ Accepted: kept as history; `instructions_project/HANDOFF_PROMPT_DOCS.md` left in place.
6. **README.md encoding.** ✅ Accepted: P0 rewrites it as UTF-8.

---

## 7. Questions before P0 (answered 2026-11-26)

1. **Merge `docs/v1.1` into `main`.** ✅ Yes. Already done: `main`, `docs/v1.1` and `origin/main` all point at the same commit (`4f503fc`), so the fast-forward is a no-op.
2. **Postgres for tests.** ✅ Unit and engine tests use no database (`InMemorySaver` and fakes). `pg`-marked tests use `TEST_DATABASE_URL`: the Neon `dev` branch locally, a Postgres service container in CI. Skipped when unset. Never the Neon `main` branch.
3. **Simulator budget.** ✅ Three tiers:
   - Tier 1 **scripted**: canned persona answers, fixed analysis values, fake providers. Zero neurons, runs in CI, covers every policy behaviour.
   - Tier 2 **mini**: 1 persona × 1 level × a 10-minute interview on real Workers AI, for daily tuning.
   - Tier 3 **full**: once, for M2 sign-off, spread across days.
   - Record/replay of LLM calls, keyed by prompt hash.
   - Whether a free second provider is needed for the persona role is decided in P4; you are asked before any account is created.
4. **Accounts.** ✅ You are creating the Cloudflare Workers AI token and the Neon project (branches `main` and `dev`). P0 writes `docs/SETUP-ACCOUNTS.md`: exact steps, Cloudflare token permission names verified against Cloudflare's current docs, env vars to fill, and how to test each.
5. **Samples.** ✅ Synthetic only (written in P3): 2 resumes and 2 JDs per level, a mix of PDF and DOCX, plus edge cases: a scanned-image PDF (no text), a non-software JD, a resume with an injected instruction, and a file over 5 MB (generated at test time, never committed). `samples/private/` is git-ignored (P0).
6. **CI.** ✅ GitHub Actions enabled on `krishdhama/Intvia`. Phase branches (`phase/*`) may be pushed so CI runs. Never push to `main` or merge without your go-ahead.
