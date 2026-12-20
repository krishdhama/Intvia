# Live checks for the owner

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
