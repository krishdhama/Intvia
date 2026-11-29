# P5 report: HTTP API (autonomous plan "P6")

| | |
|---|---|
| Date | 2026-11-29 |
| Branch | `phase/P5-api` (off `phase/P3b-graph-engine-cli`; local only, not pushed) |
| Plan | `docs/AUTONOMOUS_PLAN_P3_ONWARD.md` §P6; phase mapping in `P3a-REPORT.md` §0 |
| Result | **Done, offline.** 424 passed, 7 skipped (`pg`, `real`). `logic/` 100%. mypy strict, ruff, pre-commit clean. `docs/openapi.json` exported. Docker not installed, so the image build is live check L-9 |

---

## 1. Results

| Check | Output |
|---|---|
| `uv run pytest` | `424 passed, 7 skipped` |
| API coverage | `errors`, `limits`, `logs` 100%; `routes` 96%; `store.py` and `services_from_env` Postgres paths run under `-m pg` / live |
| `uv run mypy engine api` | `Success: no issues found in 106 source files` |
| OpenAPI | `docs/openapi.json` (a test fails if it drifts: `uv run python -m api.export_openapi`) |

Tests (`api/tests/`):

| Area | Tests |
|---|---|
| Every route | health, create → background setup → ready, status, start, events (answer / audio / silence / control), report 202 → 200, delete 204 → 404 |
| Every error code | `invalid_file_type` (magic bytes), `file_too_large`, `jd_too_short`, `invalid_level`, `invalid_event` (bad rung, bad JSON timeline, unknown type, **image field rejected**), `audio_too_large`, `active_session_exists`, `invalid_state` (events before start, start twice), `session_expired`, `session_not_found` (unknown **and malformed** ids on all 5 session routes), `quota_exhausted` (with the 05:30 IST message), `ip_daily_limit`, `provider_unavailable` (503), setup failures `unsupported_role` and `resume_unreadable` as `failed` status |
| Limits and privacy | first `X-Forwarded-For` hop, only 64-char hashes stored; one active session per IP; 1 per IP per day (C10); key points never in any response (FR-17); logger drops transcript, resume text, IP and audio |
| Disconnect resume | an event at minute 9 works; at 10 min + 1 s → 410 and status `failed / session_expired` |
| Partial report (C9) | ≥ 5 scored answers, then 11 min idle → 410, and `GET /report` returns the report with `ended_early: true` |
| Cleanup | never-started session expires; failed rows deleted after 1 h; reports deleted after 24 h (FR-43); day counters pruned |
| Fallbacks | TTS failure → `audio_mp3_b64: null`; STT failure → `fallback_transcript` used and `stt_fallback: true` |
| CORS | allowed origin echoed, other origins not |
| `pg` | `test_pg_store.py`: every `PostgresSessionStore` method, cascade on delete |

---

## 2. What was built

- `api/app.py` (factory: CORS, envelope handlers, cleanup task in the lifespan), `api/main.py` (`uvicorn api.main:app`), `api/routes.py`, `api/store.py` (in-memory + Postgres), `api/limits.py`, `api/cleanup.py`, `api/services.py`, `api/errors.py`, `api/logs.py`, `api/export_openapi.py`.
- `api/Dockerfile` (`python:3.12-slim`, uv, `--port ${PORT:-10000}`), `render.yaml` blueprint, `engine/assets/clips/.gitkeep`.
- Engine: `InterviewEngine.current_turn()` (read-only; `POST /start` returns the greeting with it); `engine.deps` exposed.
- `.env.example` already matched C0, so no change.
- New dependencies (TDD stack): `fastapi`, `uvicorn[standard]`, `python-multipart`.

---

## 3. Assumptions (D-009)

| # | Point | Choice |
|---|---|---|
| F-1 | Quota attribution: providers are shared, usage must reach the right session | A `ContextVar` (`current_session`) set around every engine call; the usage sink reads it. Report narratives run on the engine's executor thread and are counted to the day, not to the session |
| F-2 | Missing `IP_HASH_SALT` | A random salt per process (hashes still unlinkable); set it on Render |
| F-3 | `GET /report` body | The `Report` plus `created_at` and `expires_at` (master plan §6.3) |
| F-4 | Order of checks on `POST /sessions` | Fields (JD, level) → size → magic bytes → per-IP → quota |
| F-5 | FastAPI's own validation errors (missing form fields, etc.) | Mapped to `invalid_event` (422) so every error uses the envelope |
| F-6 | Multipart field types | `rung` → int, `seconds` → float before validation |
| F-7 | Docker build context | Repo root (`docker build -f api/Dockerfile .`); `render.yaml` sets `dockerContext: .` (the TDD says root directory `api/`, but the image needs `engine/` too) |
| F-8 | `quota_events` / `quota_daily` older than 7 days | `QuotaStore.prune(before)` added (in-memory and Postgres, tested); the cleanup job calls it |
| F-9 | One Postgres connection shared by all requests | `shortcut:` noted in `services_from_env`; move to a pool if requests queue |
| F-10 | CORS origins | `ALLOWED_ORIGINS` (comma-separated); defaults `http://localhost:5173` + placeholder `https://intvia.pages.dev` |

## 4. Live checks added

L-9 (Docker build + run), L-10 (API on Neon + real providers, incl. the X-Forwarded-For shape check) in `LIVE-CHECKS.md`.

## 5. Not done (by scope)

- No deploy, no Docker build (not installed), no Render or Neon calls.
