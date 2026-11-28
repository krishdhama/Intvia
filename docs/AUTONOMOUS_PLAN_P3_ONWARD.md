# Intvia: work plan from P3 onward (only work that needs no accounts, keys or pushes)

> Status: DRAFT, waiting for approval.
> After approval, paste this whole file into Claude Code at the repo root on the Windows machine. It's written as instructions to that agent.

---

## 0. Context for the agent

P0 (repo and tooling) and P2 (pure logic) are done and committed locally on `phase/P0-repo-tooling` and `phase/P2-pure-logic`. Nothing has been pushed. The owner is away today. Do **every piece of work below that can be finished and verified without the owner**, then stop.

The sources of truth are `docs/BUILD_PROMPT.md`, `docs/TECHNICAL_DESIGN.md` (v1.1), `docs/PRD.md`, `docs/SITEMAP.md`, the master plan in `docs/plan/` and `docs/DECISIONS.md`.

**Phase numbers:** this file calls the phases P3 to P8. Before you start, read the master plan in `docs/plan/`. If it numbers or splits the phases differently, use its numbers and names for branches and reports, and write the mapping at the top of the first report. Do not drop any work item listed here.

## 1. Hard rules (never break these)

1. **No account or network side effects.** Do not call Cloudflare Workers AI, Neon, Render or Cloudflare Pages. Do not create tokens. Do not read or create `.env`. Do not push. Do not touch `main`. Do not open PRs.
   - Allowed: installing packages from PyPI and npm with `uv` / `npm`, and reading public documentation pages.
2. **One branch per phase, stacked.** Never merge. Never rewrite existing commits on `phase/P0-*` or `phase/P2-*`.
3. **Leave P2 decisions under review unchanged:** stretch revisit, A-1, A-3 and A-15. Build on them exactly as committed. The only exception is the separate side branch in S1.
4. **Real-AI and real-DB work is written and tested against fakes.** Anything that needs a live call is marked with `@pytest.mark.live` (skipped without env) or `@pytest.mark.pg`. It's also added to `docs/plan/LIVE-CHECKS.md`, with the exact command the owner runs later.
5. **The P0/P2 quality bar applies to every phase:**
   - `ruff`, `mypy --strict`, `pytest` and `pre-commit --all-files` are green;
   - the frontend `lint`, `typecheck` and `test` are green;
   - no file over 300 lines;
   - prompts live in files;
   - `logic/` stays at 100% branch coverage.
6. **Stop rule.**
   - If a phase's exit check is still red after 3 honest attempts, stop that track. Write the report with what failed and why. Do not build later phases of the same track on a red phase.
   - Independent tracks (see §3) may continue.
7. **Each phase ends with:**
   - a commit, or a small series of commits;
   - `docs/plan/Pn-REPORT.md` in the same format as P2-REPORT;
   - any assumptions logged in `docs/DECISIONS.md` as new D-numbers, marked [ASSUMPTION];
   - new live checks appended to `LIVE-CHECKS.md`.
8. **No new paid service and nothing that needs a card.** Ask the owner first (that means: don't add it; note it).

## 2. Small side tasks (do these first, about 30 min)

| ID | Branch | Task | Done when |
|---|---|---|---|
| S1 | `fix/stretch-revisit-skip-current` off `phase/P2-pure-logic` | Apply the one-line fix from the P2 report: stretch revisit skips the topic being left. Flip the pinning test to the new behaviour and add a test that a different mastered topic is chosen. Log it as a proposed D-number. | Tests green. The branch **stays unmerged**: the owner chooses. |
| S2 | none (read-only) | Find what added a blank line to the top of README. Check for a BOM (`Format-Hex README.md`), `.gitattributes`, pre-commit hooks, `.editorconfig`, and PowerShell `Set-Content`/`Out-File` encoding. | Findings in the P3 report §"Notes". Fix it only if the cause is in repo config and the fix is a one-liner; otherwise just report it. |
| S3 | `docs/setup-accounts-verify` off `phase/P0-repo-tooling` | Replace the [VERIFY] in `docs/SETUP-ACCOUNTS.md` with the documented endpoint for account-owned tokens: `GET https://api.cloudflare.com/client/v4/accounts/$CF_ACCOUNT_ID/tokens/verify` with `Authorization: Bearer $CF_API_TOKEN`. (User-owned tokens use `/user/tokens/verify` instead.) Source: developers.cloudflare.com/api/resources/accounts/subresources/tokens/methods/verify | One docs commit. |

## 3. Tracks and branch graph

```
phase/P0-repo-tooling
 ├─ phase/P2-pure-logic
 │   └─ phase/P3-schemas-config
 │       └─ phase/P4-providers-quota
 │           └─ phase/P5-graph-engine-cli
 │               ├─ phase/P6-api
 │               └─ phase/P7-simulator-golden
 └─ phase/P8-frontend-mock            (independent: UI with mock data only)
```

Order of work: S1–S3 → P3 → P4 → P5 → P6 → P7 → P8.
If the engine track stops on a red phase, skip straight to P8.

---

## P3: schemas, config, remaining pure logic (`phase/P3-schemas-config`)

**Scope**
1. `events.py`: `AnswerEvent` (with `SpeechTimeline`, `body_metrics`, and `stt_meta` per C5), `SilenceEvent`, `ControlEvent`, `Turn`, `SilencePlan`, exactly as in TDD §3.1.
2. `schemas.py`, all Pydantic v2:
   - `CandidateProfile` and `JobProfile`, with `domain_check` (C12);
   - `FitAnalysis`, `Topic`, `TopicState` (incl. `revisited`), `Exchange`, `Signals`;
   - `TurnRecord`, with `audio_ref` and `rephrase_audio_ref` (C5);
   - `WrittenTurn`, with `hook` (C6);
   - `AnalyzedAnswer` and `Report`, the full §8 shape.
   - If any of these exist from P2, extend them; don't duplicate.
3. `config/policy.yaml` and `config/levels.yaml`, complete per TDD v1.1:
   - all blocks, including `agenda`, the C2 `difficulty` block, `metrics.success_p`, `min_scored_for_topic_switch`, `session.partial_report_min_scored`, `quota.per_ip_daily: 1` and the neuron rates;
   - **calibration anchors for all 15 topics × 3 levels**;
   - per-level rubric anchors.
   - Add a loader test that fails if any anchor topic is missing a level.
4. Pure logic deferred from P2:
   - `default_agenda()`;
   - the derived report sections (`topic_map`, `confidence_series`, `skill_coverage`, dimension aggregation, overall score and label);
   - `validate_hook(hook, transcript)` for C6 (lower-case, collapse whitespace, 2–12 words, verbatim substring);
   - the setup-input checks (JD ≥ 200 chars, level enum).
   - All of these are covered 100% by branch coverage.

**Exit:** the full check passes; hand-worked numbers in comments for the report scoring; a schema round-trip test (model → JSON → model) for every public model.

---

## P4: providers and quota (`phase/P4-providers-quota`)

**Scope**
1. `providers/llm.py`, `stt.py` and `tts.py`: `Protocol`s, selected by env var as in the brief.
2. `providers/fakes.py`, deterministic:
   - `ScriptedLLM` returns queued Pydantic objects per schema and records each call;
   - `FakeSTT` echoes the given text or a fixed transcript;
   - `FakeTTS` returns a tiny valid MP3 byte string.
   - Every fake counts its calls, so tests can assert "no LLM call".
3. `providers/workers_ai.py`, written against the **current** Cloudflare docs (read the public docs pages; make no API calls):
   - Qwen3 with thinking off, Whisper turbo (`language`, `initial_prompt` per C7) and MeloTTS;
   - httpx, 20 s timeout, 2 retries with exponential backoff;
   - one structured-output re-ask with the validation error, then a safe default and a log line;
   - token and audio-seconds accounting.
   - Tested only with `httpx.MockTransport` or `respx`, including the error paths (429, 5xx, timeout, invalid JSON).
4. `quota.py`:
   - pure neuron arithmetic from the `policy.yaml` rates;
   - a `QuotaStore` protocol with an in-memory implementation (tested) and a Postgres implementation (tested under `-m pg`);
   - the guard: ≥ 2,500 neurons left, else a quota error;
   - the daily UTC reset.
5. Postgres DDL in `api/` or `engine/` (wherever the TDD puts it): `sessions`, `reports`, `quota`, `turn_audio` (C5), as plain SQL migration files. Test them under `-m pg` only.
6. Scripts written but **not run**: the smoke scripts (Qwen3, Whisper, MeloTTS), `scripts/latency_probe.py` (C7) and `gen_clips.py`. Each one exits cleanly with a clear message when the env is missing. Add them to `LIVE-CHECKS.md`.

**Exit:** the full check passes; a `live` test exists for each real provider and is skipped; the docs facts the agent relied on (endpoints, payload shapes) are listed with source links in the report, marked [VERIFY-LIVE].

---

## P5: graph, engine facade, CLI (`phase/P5-graph-engine-cli`)

**Scope**
1. `graph/state.py`: `InterviewState` per TDD v1.1, incl. `recent_p`, `since_change`, `extensions_done`, `silence_rung` and `next_move`.
2. One file per node in `graph/nodes/`, including `extend_agenda` (C1). Nodes only orchestrate; all decisions call `logic/`.
3. `graph/prompts/*.md`, one per LLM node, versioned:
   - resume, JD and transcripts go inside delimiters (injection defence);
   - the persona rules from §7.8;
   - the `hook` requirement for same-topic moves.
4. `graph/build.py`:
   - the wiring per the v1.1 state diagram;
   - a checkpointer factory: the in-memory saver for tests and CLI, `PostgresSaver` when `DATABASE_URL` is set (only `-m pg` covers this).
5. An injectable `Clock`, so a 30-minute interview runs instantly in tests. `started_at` is set at `begin()` (C11).
6. `engine.py` `InterviewEngine`:
   - `start` / `begin` / `send` / `report`;
   - transcribe **before** resuming the graph (C5);
   - an `AudioStore` protocol (in-memory implementation now, Postgres under `pg`);
   - `Turn.audio_mp3` filled from the store;
   - REPEAT re-emits from the store with no LLM and no TTS call.
7. `cli.py`:
   - `--resume --jd --level`, plus `--fake` (scripted providers) for offline runs;
   - commands `/silence`, `/repeat`, `/skip`, `/end`.
8. `samples/`: 3 synthetic resumes (one per level, as both PDF and DOCX, generated by a script, so no personal data), 3 software JDs and 1 non-software JD.

**Tests (fakes only)**
- A full interview at each level ends with a valid `Report` that passes the schema.
- Each route of `route_event`.
- Interrupt/resume via `Command(resume=…)`.
- Silence and control events make **zero** LLM calls (assert on the fake's call count).
- The silence ladder end to end: nudge 1 → nudge 2 → SWITCH, with the topic marked struggling.
- A WRAP at ≤ 120 s remaining.
- Agenda extension, then stretch revisit, then WRAP (C1).
- An invalid LLM output → one re-ask → safe default.
- A `hook` that isn't in the transcript → re-ask → fallback.
- `unsupported_role` on the non-software JD.
- Body metrics are stored but never read by `choose_move`.

**Exit:** the full check passes; `uv run python -m intvia.cli --fake --resume samples/... --level sde1` completes and prints a report path. Paste the transcript excerpt into the report.

---

## P6: HTTP API (`phase/P6-api`)

**Scope**
1. FastAPI per TDD §5:
   - all 7 routes under `/api`;
   - the `{error:{code,message}}` envelope with the v1.1 error codes, incl. `unsupported_role`;
   - UUID4 session IDs.
2. Uploads:
   - magic-byte validation for PDF/DOCX;
   - resume ≤ 5 MB;
   - answer audio ≤ 3 min and ≤ 5 MB. Keep the size limit configurable, because the WAV fallback in C7 may raise it.
3. Setup runs in the background, with the `preparing → ready | error` statuses.
4. Session store protocol: in-memory implementation (tested) and Postgres (under `pg`).
5. Limits and privacy:
   - the IP comes from the first `X-Forwarded-For` hop, hashed with a daily salt;
   - one active session per IP, `per_ip_daily: 1`;
   - quota guard → 429;
   - mid-interview quota error → `audio: null`, `stt_fallback: true`.
6. Cleanup job:
   - expiry after 10 min, with a partial report if ≥ 5 scored answers (C9);
   - resume text and audio deleted at report time;
   - reports deleted after 24 h.
   - Use an injectable clock.
7. CORS: a Pages domain placeholder plus localhost. A logging filter that never logs resume text, transcripts or audio, with a test for it.
8. Deployment files:
   - `Dockerfile` (`python:3.12-slim`, `--port ${PORT:-8000}`);
   - optionally a `render.yaml` blueprint;
   - `.env.example` updated per C0.
   - **Do not deploy.** Build the image only if Docker is already installed locally; otherwise add the build to `LIVE-CHECKS.md`.

**Tests:** `TestClient` with a fake-provider engine. Cover every route, every error code, the 202 for a report still being written, disconnect-resume within 10 min, and the per-IP limit.
**Exit:** the full check passes; an OpenAPI JSON exported to `docs/openapi.json`, which the frontend will use later.

---

## P7: offline simulator and golden set (`phase/P7-simulator-golden`)

**Scope**
1. `simulator/`:
   - the 6 personas from brief §9, implemented **offline**: each persona is a seeded, scripted candidate plus a persona-aware fake analyzer that emits signal distributions typical of that persona;
   - synthetic timelines;
   - a simulated clock.
2. Policy-level checks that can run offline:
   - silent: the ladder runs, there's no crash, and the topic is marked struggling;
   - strong: rung ≥ 3 on at least 2 topics, difficulty rises, and **still interviewing at minute 27** (C1);
   - confidently wrong: at least 1 CHALLENGE;
   - every persona: mean-P settles in band, no repeated concept, the interview ends by 30:00.
3. If a check fails, tune `policy.yaml` within the brief's limits and log each change as a D-number. The report must state clearly that **tuning on fakes is provisional** until the live run.
4. Golden set: 6 answers per level with expected ratings in `samples/golden/`, plus an evaluator harness (`-m live`) that checks the analyzer lands within ±1. Expected ratings are marked "owner to review".
5. Add these to `LIVE-CHECKS.md`: the real-LLM persona runs, the LLM level-judge check (≥ 80%) and the golden evaluator.

**Exit:** the offline simulator report prints all offline checks green, or explains which aren't and why.

---

## P8: frontend with mock data (`phase/P8-frontend-mock`, off P0)

**Scope:** the project doc `UI_PAGE_PROMPTS.md`, Prompts 0–10, built on the P0 frontend scaffold. Copy that doc into `docs/` if it isn't already there.
1. The design system:
   - tokens, fonts, the 11 shared components and the Gallery;
   - the AA contrast check scripted as a vitest test over the token pairs.
2. All pages and states, each with the DevStateSwitcher and mock data. This includes the v1.1 states: on-device speech unavailable, typing, unsupported role and partial report.
3. Pure, testable logic, written in TypeScript with vitest and fake timers (no browser needed):
   - a reducer for the interview-room state machine;
   - a `SilencePlan` executor;
   - the end-of-turn heuristic (unfinished-sentence words, 1.5 s / 2.5 s / 5 s pauses);
   - a keystroke-based typed-answer timeline (C8).
4. An API client typed from `docs/openapi.json` if P6 finished; otherwise hand-written types matching TDD §5.
5. **Out of scope today** (these need a human with a mic and camera): real MediaRecorder, VAD, on-device Web Speech, MediaPipe and barge-in. Leave clean interfaces and fake implementations; add them to `LIVE-CHECKS.md`.

**Exit:**
- lint, typecheck and test are green;
- `npm run build` succeeds;
- with the dev server running, check each page at 1366×768 and 1440×900 using whatever browser tool is available. If none is available, list the manual checks in `LIVE-CHECKS.md`.

---

## 4. What stays for the owner (do not attempt)

- Cloudflare token, Neon project, `.env`, `pytest -m pg` / `-m live`, and pushes and CI (the five steps from the P2 hand-off).
- The M0 live checks: the smoke scripts, `latency_probe.py` (p50/p95 into DECISIONS), and whether Whisper accepts webm/opus (C7).
- Reviewing the P2 decisions (stretch revisit → S1 branch, A-1, A-3, A-15), the golden-set expected ratings and any provisional `policy.yaml` tuning.
- The real voice, camera and browser test, Render and Pages deploy, and `gen_clips.py`.

## 5. Final hand-off (when everything above is done or stopped)

Write `docs/plan/OVERNIGHT-SUMMARY.md` on the last branch, and print it, with:
1. a table: branch → phase → status (green / stopped) → test counts → report path;
2. the decisions that need review, newest first, with their D-numbers;
3. the complete `LIVE-CHECKS.md` checklist, in the order to run it;
4. the suggested push/merge order: P0 → P2 → P3 → P4 → P5 → P6 → P7, with P8 any time after P0, and S1/S3 as the owner chooses.
