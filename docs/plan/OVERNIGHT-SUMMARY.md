# Overnight summary: autonomous plan P3 onward

| | |
|---|---|
| Dates | 2026-11-28 to 2026-11-29 |
| Plan | `docs/AUTONOMOUS_PLAN_P3_ONWARD.md` (on the engine branches) |
| Pushed / merged | **Nothing.** All branches are local; `main` untouched |
| Network | No Cloudflare, Neon or Render calls; only PyPI/npm installs and public docs pages |

Branch names follow the master plan's phase numbers (mapping in `P3a-REPORT.md` §0): autonomous P3 → **P3a**, P4 → **P1**, P5 → **P3b**, P6 → **P5**, P7 → **P4**, P8 → **P6**.

---

## 1. Branches

| Branch | Off | Phase | Status | Tests | Report |
|---|---|---|---|---|---|
| `fix/stretch-revisit-skip-current` | P2 | S1 stretch-revisit fix | ✅ green, **unmerged by design** | 194 passed, 1 skipped | P3a-REPORT §5, D-005 (on that branch) |
| `docs/setup-accounts-verify` | P0 | S3 token verify endpoint | ✅ docs only | — | P3a-REPORT §5 |
| `phase/P3a-schemas-config` | P2 | P3a schemas, config, report logic | ✅ green | 287 passed, 1 skipped | `P3a-REPORT.md` |
| `phase/P1-providers-quota` | P3a | P1 providers + quota | ✅ green (offline) | 342 passed, 4 skipped | `P1-REPORT.md` |
| `phase/P3b-graph-engine-cli` | P1 | P3b graph, engine, CLI | ✅ green | 390 passed, 6 skipped | `P3b-REPORT.md` |
| `phase/P5-api` | P3b | P5 HTTP API | ✅ green | 424 passed, 7 skipped | `P5-REPORT.md` |
| `phase/P4-simulator-golden` | P3b | P4 simulator (tier 1) + golden set | ✅ green; 16/18 persona runs pass, 2 = finding G-1 | 404 passed, 6 skipped, 18 `real` deselected | `P4-REPORT.md` |
| `phase/P6-frontend-mock` | P0 | P6 frontend, mock data | ✅ green | vitest 45 passed; lint, typecheck, build clean | `P6-REPORT.md` (this branch) |

Every Python branch: ruff, `mypy --strict`, pytest and pre-commit clean; `logic/` at 100% branch coverage; no file over 300 lines. S2 (README blank line) needed no fix: the first commit's README was UTF-16 with a BOM written by PowerShell 5.1 (P3a-REPORT §5).

---

## 2. Decisions that need your review (newest first)

| ID | Where | What to decide |
|---|---|---|
| **D-011** | P6 | Frontend built from the PNG because `UI_PAGE_PROMPTS.md` is missing; custom 40-line router and system fonts instead of new packages. Add the prompts file when you have it |
| **D-010** | P4 | **G-1:** a nervous but correct sde1/sde2 candidate can't be DEEPENed (P = 0.6K + 0.4C can't reach 0.75 when C ≈ 0.4). **G-2:** a mostly silent candidate's interview ends at ~12 min. No tuning applied; decide after real runs |
| **D-009** | P5 | API details: quota attribution via ContextVar, random salt if `IP_HASH_SALT` is unset, `created_at`/`expires_at` on reports, Docker context at repo root |
| **D-008** | P3b | Engine wiring: caller-made `session_id`, `report_gate` interrupt, REPEAT re-emits the open question, new `lines.fallback_switch` in `policy.yaml` |
| **D-007** | P1 | ⚠ **Cloudflare marks Qwen3-30B-A3B and MeloTTS deprecated (2026-11-20).** Pick replacements (`LLM_MODEL`, `TTS_MODEL`). Also: Qwen3 JSON mode isn't documented; thinking is turned off via `/no_think` |
| **D-006** | P3a | Schema/report assumptions (`records.py`, default agenda shape, hook overlap rule, praise list) |
| **D-005** | S1 branch | **Proposed:** a stretch revisit skips the topic being left. Merge the S1 branch or drop it |
| D-004 A-1, A-3, A-15 | P2 | Still open from P2 (unchanged): `choose_move` signature, no double extension, P = 0 handling on rung 3 |
| Golden ratings | P4 | `samples/golden/*.yaml` expected ratings are mine: review before L-13 |

---

## 3. Suggested push / merge order

1. `phase/P0-repo-tooling` → `phase/P2-pure-logic` → `phase/P3a-schemas-config` → `phase/P1-providers-quota` → `phase/P3b-graph-engine-cli` → `phase/P5-api` → `phase/P4-simulator-golden`.
2. `phase/P6-frontend-mock` any time after P0.
3. `fix/stretch-revisit-skip-current` (S1) and `docs/setup-accounts-verify` (S3) when you choose.

Expected merge conflicts (append-only files): `docs/DECISIONS.md` and `docs/plan/LIVE-CHECKS.md` between P5 (D-009, L-9/L-10) and P4 (D-010, L-11–L-13), and D-011 on P6. Keep both sides, in D-number order. `pyproject.toml` `pythonpath`/ruff settings also differ slightly between P5 and P4: keep the union.

---

## 4. Live checks, in the order to run them

L-1 to L-10 are copied from `phase/P5-api`, L-11 to L-13 from `phase/P4-simulator-golden`; L-14 and L-15 are new on this branch.

### Before you start

Everything here needs a real account, key, database, microphone or browser, so the unattended build wrote and faked it but never ran it.

**Before you start:** copy `.env.example` to `.env` and fill it in (`docs/SETUP-ACCOUNTS.md`), then load it in PowerShell:

```powershell
Get-Content .env | Where-Object { $_ -match '^\s*([A-Z_]+)=(.+)$' } | ForEach-Object { Set-Item "env:$($Matches[1])" $Matches[2] }
```

Real-provider tests use the marker `real` (deselected by default). Postgres tests use `pg` and need `TEST_DATABASE_URL` (Neon `dev` branch, never `main`).

Run the sections in order. Tick each box and paste results into `docs/DECISIONS.md` where a step says so.

---

## L-1 Smoke test each model (P1) · ~10 neurons

```powershell
uv run python engine/scripts/smoke.py all
```

- [ ] Prints `llm OK`, `tts OK` (MP3 header: True) and `stt OK`. Exit code 0.
- [ ] If `llm` fails with HTTP 400, Qwen3 may want `prompt` instead of `messages` (P1-REPORT V-2).
- [ ] If either model answers "deprecated" or 404, pick a replacement (P1-REPORT, top) and set `LLM_MODEL` / `TTS_MODEL` in `.env`.

## L-2 Real-provider tests (P1) · ~10 neurons

```powershell
uv run pytest -m real -v --no-cov
```

- [ ] `test_live_providers.py`: 3 passed (structured JSON, TTS → STT round trip, JSON-schema mode).

## L-3 Whisper input format (P1, C7)

Record ~10 s from the browser as `audio/webm;codecs=opus` (any recorder page, or `ffmpeg -i in.wav -c:a libopus answer.webm`), then:

```powershell
uv run python engine/scripts/smoke.py stt --audio answer.webm
```

- [ ] `accepted` → record "Whisper accepts webm/opus" in `docs/DECISIONS.md`.
- [ ] `rejected` → try `answer.ogg` (Ogg/Opus), else 16 kHz WAV. If WAV: set `uploads.max_answer_bytes` to 6291456 in `policy.yaml` and note it (TDD §12).

## L-4 Latency probe (P1, M0) · ~1,200 neurons for 10 runs

```powershell
uv run python engine/scripts/latency_probe.py --runs 10 --record
```

- [ ] Gives the new `D-XXX` entry in `docs/DECISIONS.md` its number.
- [ ] If p50 turn > 6 s, write down the options (trim context, shorter outputs, smaller `write_turn` model, another provider).

## L-5 Postgres tests (P1) · Neon `dev` branch only

```powershell
$env:TEST_DATABASE_URL = "<Neon dev branch pooled URL>"
uv run pytest -m pg -v --no-cov
```

- [ ] `test_pg_smoke.py` and `test_pg_db.py` pass (migrations twice, quota store).

## L-6 Pre-voice the fixed lines (P1) · a few neurons

```powershell
uv run python engine/scripts/gen_clips.py
```

- [ ] 15 MP3s in `engine/assets/clips/` and `frontend/public/clips/`. Listen to two of them, then commit both folders.

## L-7 A real text interview in the terminal (P3b) · ~1,500 neurons

```powershell
uv run python -m intvia.cli --resume samples/resume_sde1.pdf --jd samples/jd_sde1.txt --level sde1
```

Answer a few questions in your own words; try `/silence` three times, `/repeat`, `/skip`, `/end`.

- [ ] Questions build on your words (the quoted hook), stay under 40 words, never praise or give hints.
- [ ] `/silence` gives nudge 1, then the rephrase, then a bridge to a new topic.
- [ ] The report JSON in `reports/` has narrative text (not "Narrative unavailable").
- [ ] Repeat with `samples/jd_nurse.txt`: prints `Setup failed: unsupported_role`.

## L-8 Engine on Postgres (P3b)

```powershell
$env:TEST_DATABASE_URL = "<Neon dev branch pooled URL>"
uv run pytest -m pg -v --no-cov engine/tests/test_pg_engine.py
```

- [ ] Audio store and a `PostgresSaver` interview pass; `delete` removes the thread.

## L-9 Build and run the API image (P5) · needs Docker Desktop

```powershell
docker build -f api/Dockerfile -t intvia-api .
docker run --rm -p 10000:10000 -e LLM_PROVIDER=fake -e STT_PROVIDER=fake -e TTS_PROVIDER=fake intvia-api
curl.exe http://localhost:10000/api/health
```

- [ ] The image builds; `/api/health` returns `{"status":"ok","quota_remaining":10000}`.

## L-10 API against Neon and Workers AI (P5) · ~1,500 neurons

```powershell
uv run uvicorn api.main:app --port 10000
```

In another window, create a session with a sample (replace the path if needed):

```powershell
curl.exe -F "resume=@samples/resume_sde1.pdf" -F "job_description=<samples/jd_sde1.txt" -F "level=sde1" http://localhost:10000/api/sessions
curl.exe http://localhost:10000/api/sessions/<id>
```

- [ ] Status goes `preparing` → `ready` within ~20 s (NFR-04).
- [ ] `POST /api/sessions/<id>/start` returns the greeting; `quota_events` rows appear in Neon.
- [ ] After deploying to Render (M6): log the `X-Forwarded-For` header shape once in staging and confirm the client IP is the first hop (TDD §12 [ASSUMPTION]); remove that log line afterwards.
## L-11 Tier 2 simulator: one real-LLM mini run (P4) · ~800 neurons

Not built yet: tier 2 needs an LLM-played candidate (master plan §7 Q3). Build it in M2 by giving `simulator.personas.Candidate` an LLM mode that answers from a persona prompt, and running `simulate()` with `build(Settings(), cfg)` providers for the interviewer.

- [ ] 1 persona × 1 level × a 10-minute interview completes on Workers AI.
- [ ] Record neurons used (from `quota_events`) in `docs/DECISIONS.md`.

## L-12 Tier 3 full sign-off + LLM level judge (P4) · ~30k neurons, spread over days

- [ ] 6 personas × 3 levels on real providers; every check in `P4-REPORT.md` §1 green, **including** the success rate 50–75% (`metrics.success_p`), which is not gated offline.
- [ ] Decide G-1 (nervous DEEPEN) and G-2 (silent ends at 12 min) from `P4-REPORT.md` §3 with these real numbers; log any `policy.yaml` change as a D-number.
- [ ] LLM level judge: an LLM rates a sample of each run's questions as appropriate for the level; need ≥ 80%. (The judge prompt is not written yet; add `engine/simulator/level_judge.py` with a `prompts/`-style file when starting M2.)

## L-13 Golden-set evaluator (P4) · ~500 neurons

First review the expected ratings in `samples/golden/*.yaml` (status: owner to review), then:

```powershell
uv run pytest -m real engine/tests/test_golden.py -v --no-cov
```

- [ ] All 18 within ±1 on every dimension. For a miss, decide whether the rubric anchor in `levels.yaml`, the prompt, or the expected rating is wrong.

## L-14 Frontend visual check (P6) · no neurons

```powershell
cd frontend
npm run dev
```

Open each page at **1366×768** and **1440×900** (browser dev tools → device toolbar). Use the "Dev state" box (bottom right) to step through every state.

- [ ] `/`, `/setup`, `/interview/demo`, `/report/demo` match `docs/ui/design-system.png` pages 01–04 (allowing for the doc-driven differences in `P6-REPORT.md` §3).
- [ ] `/consent`, `/check`, `/preparing/demo`, `/privacy`, `/about`, `/nope` (404) look consistent with them.
- [ ] Keyboard only: Tab reaches every control with a visible focus ring; the level picker works with arrow keys.
- [ ] `/report/demo` → Download as PDF → A4 preview has no cut-off sections and hides the buttons.
- [ ] `/dev/gallery` shows every component.

## L-15 Real devices in the browser (master plan P7/P8) · needs mic and camera

Not built in mock mode (P6-REPORT §5): MediaRecorder, Silero VAD, on-device Web Speech (`processLocally`), MediaPipe, audio playback and clips, barge-in, shortcut handlers. The reducer, silence timers, end-of-turn check and timelines they plug into are built and tested.

- [ ] Wire them to `src/interview/*`, then run one full 30-minute spoken interview against the local API (NFR-01 p50 ≤ 6 s; record real neuron use).

---

## 5. What stays for you (not attempted)

- Cloudflare token, Neon project, `.env`; `pytest -m pg` / `-m real`; pushes and CI.
- The M0 live checks (L-1 to L-6), including the latency probe and the Whisper webm/opus check.
- Reviewing D-005 (S1), D-004 A-1/A-3/A-15, D-007 (model deprecation), D-010 (G-1, G-2), the golden ratings and any `policy.yaml` tuning.
- Real voice, camera and browser testing; Render and Pages deploys; `gen_clips.py`.
