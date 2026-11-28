# P1 report: providers and quota (autonomous plan "P4")

| | |
|---|---|
| Date | 2026-11-28 |
| Branch | `phase/P1-providers-quota` (off `phase/P3a-schemas-config`; local only, not pushed) |
| Plan | `docs/AUTONOMOUS_PLAN_P3_ONWARD.md` §P4; phase mapping in `P3a-REPORT.md` §0 |
| Result | **Done, offline.** 342 passed, 4 skipped (3 `pg`, 1 `real` module). `logic/` 100%. mypy strict, ruff, pre-commit clean. No real API call and no database call was made |

## ⚠ Needs your decision first

**Cloudflare marks both `@cf/qwen/qwen3-30b-a3b-fp8` and `@cf/myshell-ai/melotts` "Deprecated 11/20/2026"** on their model pages (read 2026-11-28). The TDD's LLM and TTS may stop working at any time.
- The code keeps the TDD defaults. Both are env vars (`LLM_MODEL`, `TTS_MODEL`), so swapping is a one-line `.env` change, as long as the replacement takes the same request shape.
- The first live check below shows whether they still answer. Pick replacements before any long run. Whisper turbo is not deprecated.

---

## 1. Results

| Check | Output |
|---|---|
| `uv run pytest` | `342 passed, 4 skipped` |
| `logic/` branch coverage | 100% (565 stmts, 198 branches) |
| `providers/` coverage | 100% (`workers_ai.py` 115 stmts, 26 branches) |
| `quota.py` / `db/` | 79% / 55% without a database: the uncovered lines are the Postgres paths, run by `-m pg` |
| `uv run mypy engine api` | `Success: no issues found in 59 source files` |
| Largest new files | `workers_ai.py` 196, `test_workers_ai.py` 248, `test_scripts.py` ~140 |

New tests:

| File | Tests | Covers |
|---|---|---|
| `test_workers_ai.py` | 21 | URL, Bearer header, payloads; `/no_think` added (thinking off) without touching the caller's messages; both Qwen output shapes; `usage` vs chars/4 estimate; **429 → 503 → success with 1 s, 2 s backoff**; **timeouts** exhaust 3 attempts; persistent 429 = quota error; quota wording on a 4xx; other 4xx not retried; **invalid JSON**, missing `result`; JSON-mode failure → resend without `response_format`; Whisper payload and duration fallback; MeloTTS JSON-base64 and raw `audio/mpeg` |
| `test_providers.py` | 17 | `extract_json` (think blocks, fences, chatter); `ask_structured`: valid, **invalid → re-ask with the validation error → valid**, invalid twice → default + `llm_default_used` log, code checks, `default=None` raises; ScriptedLLM queue/responder/LookupError/usage; FakeSTT/FakeTTS (valid MP3 frame, failure modes); provider selection incl. missing creds and unknown names |
| `test_quota.py` | 13 | neurons (hand-worked: 3.5k in + 350 out = 26.85375), **UTC-day reset** incl. 05:30 IST boundary, active-session reserve, guard at exactly 2,500, meter per day and session, migration DDL is idempotent |
| `test_scripts.py` | 8 | each script exits **2** with a message naming `CF_ACCOUNT_ID, CF_API_TOKEN`; each runs end to end on fakes; `gen_clips` writes 15 clips to both folders and skips existing ones; clip refs |
| `test_pg_db.py` | 2 (`pg`) | migrations create the 6 tables, twice; Postgres quota store |
| `test_live_providers.py` | 3 (`real`) | Qwen3 structured, MeloTTS → Whisper round trip, JSON-schema mode with a nested schema |

Commit: `30d2122` feat(providers,quota). This report: the next commit.

---

## 2. What was built

- `providers/base.py` (`Usage`, `ProviderError(quota=…)`, `speech_seconds`), `llm.py` (`LLMProvider`, `ask_structured`), `stt.py`, `tts.py`, `fakes.py`, `workers_ai.py`, `__init__.py` (`build()` from `LLM_PROVIDER` / `STT_PROVIDER` / `TTS_PROVIDER`).
- `quota.py`: `neurons`, `quota_day`, `remaining` (reserve per active session), `guard` → `QuotaError`, `QuotaStore` protocol, `InMemoryQuotaStore`, `PostgresQuotaStore`, `QuotaMeter` (a usage sink).
- `db/migrations/001_init.sql` + `db.migrate()`: `sessions`, `reports`, `turn_audio`, `quota_daily`, `quota_events`, `ip_daily` (`CREATE … IF NOT EXISTS`). They live in the engine because the engine's quota and audio stores use them; the API calls `migrate()` at startup.
- `clips.py`: clip names for every fixed line (`clip:<name>` refs).
- `engine/scripts/`: `smoke.py`, `latency_probe.py`, `gen_clips.py` (+ `_common.py`).
- New dependencies: `httpx`, `psycopg[binary]` (TDD stack). No `respx`: `httpx.MockTransport` is enough.

---

## 3. Docs facts relied on [VERIFY-LIVE]

Read 2026-11-28. Nothing here was tried against the real API.

| # | Fact | Source | How the code copes if it is wrong |
|---|---|---|---|
| V-1 | REST endpoint `POST https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}`, `Authorization: Bearer`, envelope `{result, success, errors, messages}`; token needs Workers AI Read + Edit | <https://developers.cloudflare.com/workers-ai/get-started/rest-api/> | — |
| V-2 | Qwen3's **input schema lists only `prompt`**, but the page's examples send `messages`. The code sends `messages` | <https://developers.cloudflare.com/workers-ai/models/qwen3-30b-a3b-fp8/> | If `messages` is rejected, the smoke test fails with HTTP 400: switch `WorkersAILLM` to a flattened `prompt` |
| V-3 | Qwen3 output is OpenAI-style: `choices[0].message.content`, `usage.prompt_tokens/completion_tokens` | same page (output schema) | Also accepts `{response: …}`; without `usage`, tokens = chars/4 |
| V-4 | Qwen3's schema accepts `response_format` `{type: json_schema, json_schema}`, but the JSON mode page does **not** list Qwen3 | <https://developers.cloudflare.com/workers-ai/features/json-mode/> | On a non-quota error the call is retried once without `response_format`; `ask_structured` validates anyway |
| V-5 | **No documented flag turns thinking off.** The code appends Qwen's `/no_think` soft switch to the system prompt and strips `<think>…</think>` from replies | not on the page (Qwen convention) | If thinking still runs, latency and output tokens rise: the probe shows it |
| V-6 | Whisper turbo: `audio` = base64 string, `language`, `initial_prompt`; output `text`, `transcription_info.duration`. **Accepted containers are not listed** | <https://developers.cloudflare.com/workers-ai/models/whisper-large-v3-turbo/> | Duration falls back to bytes / 4000 (32 kbps). The webm/opus check is live check L-3 |
| V-7 | MeloTTS: `prompt`, `lang` (default `en`); output base64 `audio` in JSON **or** raw `audio/mpeg` | <https://developers.cloudflare.com/workers-ai/models/melotts/> | Both handled by content type |
| V-8 | **Deprecated 11/20/2026:** Qwen3-30B-A3B and MeloTTS | the two model pages | See the top of this report |
| V-9 | Pages give prices in **USD**, not neurons (Qwen3 $0.0509 / $0.335 per M tokens; Whisper $0.000513 / audio min; MeloTTS $0.000205 / audio min). `policy.yaml` keeps the TDD's neuron rates | the model pages | Re-measure real neuron use in M3 via `quota_events` |
| V-10 | The exact daily-limit error is not documented | — | Any 429, or any error text that mentions "neuron" or "quota", counts as a quota error |

---

## 4. Assumptions (D-007)

| # | Point | Choice |
|---|---|---|
| C-1 | Where the re-ask lives | One generic `ask_structured()` for every LLM node; code checks plug in as `check` |
| C-2 | Scripted fake keying | Replies are keyed by the JSON-schema title (the Pydantic model name) |
| C-3 | TTS audio seconds for the quota | 2.5 words/s estimate (`shortcut:` comment); replace with the MP3 duration after M0 |
| C-4 | Max output tokens | 1,024 per LLM call |
| C-5 | Migrations location | `engine/intvia/db/migrations/` (the engine's stores use the tables; the API runs `migrate()`) |
| C-6 | `latency_probe --record` | Appends a `D-XXX` entry for the owner to number; never run unattended |
| C-7 | Device-check clip text | "This is how your interviewer will sound. If you can hear this clearly, you're ready." |

---

## 5. Live checks added

L-1 to L-5 in `docs/plan/LIVE-CHECKS.md` (smoke, latency probe, Whisper format, `real` tests, `pg` tests, clips).

## 6. Not done (by scope)

- No call to Workers AI, no `.env`, no Neon. The smoke scripts, probe and `gen_clips.py` are for the owner.
- No clips committed yet (`engine/assets/clips/` is empty until `gen_clips.py` runs).
