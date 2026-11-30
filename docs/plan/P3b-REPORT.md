# P3b report: graph, engine facade, CLI (autonomous plan "P5")

| | |
|---|---|
| Date | 2026-11-29 |
| Branch | `phase/P3b-graph-engine-cli` (off `phase/P1-providers-quota`; local only, not pushed) |
| Plan | `docs/AUTONOMOUS_PLAN_P3_ONWARD.md` §P5; phase mapping in `P3a-REPORT.md` §0 |
| Result | **Done, offline.** 390 passed, 6 skipped (`pg`, `real`). `logic/` 100% branch; engine 98% (the rest is Postgres-only code). mypy strict, ruff, pre-commit clean |

---

## 1. Results

| Check | Output |
|---|---|
| `uv run pytest` | `390 passed, 6 skipped` |
| `logic/` coverage | 100% (623 stmts, 220 branches), now including `logic/agenda.py` |
| Engine coverage | 98%; uncovered = `PostgresSaver`/`PostgresAudioStore`/`migrate` (run by `-m pg`) and two defensive lines |
| `uv run mypy engine api` | `Success: no issues found in 91 source files` |
| Largest files | `engine.py` 235, `fake_brain.py` 218, `test_engine_nodes.py` 186 (all ≤ 300) |
| Exit check | `uv run python -m intvia.cli --fake --resume samples/resume_sde1.pdf --jd samples/jd_sde1.txt --level sde1` completes and prints the report path (excerpt below) |

```text
[30:00] Interviewer (greeting): Hi, thanks for joining. We have about thirty minutes, ... walk me through your background.
[29:59] Interviewer (question): Let's talk about python. How would you explain it at depth 2?
[29:59] Interviewer (follow_up): You said I built the checkout. How does that hold up for python in case 2?
[29:59] Interviewer (nudge): Take your time; thinking out loud is fine.
[29:59] Interviewer (nudge): In simple terms, what is python?
[29:59] Interviewer (bridge): Let's talk about postgres. How would you explain it at depth 2?
[29:59] Interviewer (bridge): Let's talk about postgres. How would you explain it at depth 2?     <- /repeat
[29:59] Interviewer (bridge): Let's talk about redis. How would you explain it at depth 2?        <- /skip
[29:59] Interviewer (closing): That's all we have time for. Thank you for your time today. ...
Report written to reports\report-d8e218c3-46b8-443d-ab87-0c544276ce3f.json
```

The lines are the fake brain's templates, not real interviewer quality. The real wording comes from Qwen3 via `prompts/v1_write_turn.md` (live check L-7).

Required tests:

| Requirement | Test |
|---|---|
| Full interview at each level → valid `Report` | `test_full_interview_at_each_level_ends_with_a_valid_report` (intern, sde1, sde2; round-trips, ends by 30:00, purged after `on_report`) |
| Each route of `route_event` | `test_route_event` (answer, silence, control) + `test_route_event_rejects_unknown` |
| Interrupt/resume via `Command(resume=…)` | `test_graph_pauses_at_listen_and_resumes` (`next == ("listen",)`, `started_at` set by `begin`, C11) |
| Silence and control → **zero** LLM calls | `test_silence_ladder_makes_no_llm_or_tts_calls_then_switches`, `test_repeat_and_mid_answer_records_make_no_calls` |
| Silence ladder nudge 1 → nudge 2 → SWITCH, topic struggling | same test: `nudge1` text, pre-voiced rephrase, then bridge; no-answer P = 0 with 2 nudges |
| WRAP at ≤ 120 s | `test_wrap_when_two_minutes_or_less_remain` |
| Extension, then stretch revisit, then WRAP (C1) | `test_extension_then_revisit_then_wrap` (empty extensions queued → revisit ≥ 1 → done), `test_extension_adds_topics` |
| Invalid LLM output → re-ask → safe default | `test_invalid_analysis_reasks_then_safe_default` |
| Hook not in transcript → re-ask → fallback | `test_hook_not_in_transcript_reasks_then_falls_back` |
| `unsupported_role` on the non-software JD | `test_setup_failures` (also `resume_unreadable`, `jd_too_short`, `provider_unavailable`) |
| Body metrics stored, never read by `choose_move` | `test_body_metrics_are_stored_but_never_change_moves` (identical turns and moves with extreme metrics vs none) + the P2 signature test |
| No audio bytes in any checkpoint | `test_no_audio_bytes_in_any_checkpoint` (walks every checkpoint's channel values) |
| STT fallback, TTS null | `test_stt_failure_uses_fallback_text`, `test_tts_failure_leaves_audio_null` |
| Provider outage mid-interview | `test_every_llm_node_survives_a_provider_outage` (analysis default, fallback question, "Narrative unavailable") |
| `pg` | `test_pg_engine.py`: Postgres audio store, interview on `PostgresSaver`, delete |

---

## 2. What was built

- `graph/state.py`: `InterviewState` (TDD §3.3 fields plus `resume_text`, `jd_text`, `decision`, `error_code`, `warning`, `ended_early`).
- `graph/nodes/`: `parse_inputs`, `analyze_fit`, `build_agenda`, `open_interview`, `speak`, `listen` (+ `route_event`), `transcribe`, `analyze_answer`, `score_signals`, `choose_move`, `extend_agenda`, `write_turn`, `close_interview` (+ `report_gate`), `generate_report`. Every decision calls `logic/`.
- `graph/prompts/`: `v1_shared.md` and one file per LLM node, plus `v1_moves.md` (per-move instructions). Untrusted text only enters through `data()` (nonce delimiters, delimiter stripping).
- `graph/build.py`: v1.1 wiring; `checkpointer(DATABASE_URL)` → `InMemorySaver` or `PostgresSaver` (+ `setup()`), both with an explicit msgpack allowlist of Intvia's models.
- `engine.py`: `InterviewEngine.start/begin/send/report/status/delete/end_early`; `SetupError`, `SessionNotFound`, `ReportNotReady`, `InvalidState`; `Clock` injectable; background report executor.
- `audio_store.py`, `documents.py` (magic bytes + PyMuPDF / python-docx), `logic/agenda.py`, `providers/fake_brain.py`, `cli.py`, `samples/` + `make_samples.py`.
- New dependencies (TDD stack): `langgraph`, `langgraph-checkpoint-postgres`, `pymupdf`, `python-docx`.

---

## 3. Assumptions (D-008)

| # | Point | Choice |
|---|---|---|
| E-1 | `engine.start(...)` returns a `Turn`, so the caller can't learn a generated id | `session_id` is a required keyword argument; the API, CLI and simulator make the UUID4 |
| E-2 | How `send` returns the closing turn before `generate_report` runs | A `report_gate` interrupt after the closing `speak`; the engine resumes it on its executor (inline with `background=False`) |
| E-3 | REPEAT after a nudge | Re-emits the open question (not the nudge), with `remaining_s` updated |
| E-4 | Nudges, repeats and mid-answer records | Change `last_turn` only; no new `Exchange`, so the answer still meets the question's key points |
| E-5 | `time_used_s` | Added when an exchange closes (answer, rung 3, skip, end), before the policy runs, so the topic cap sees it |
| E-6 | `write_turn` fallback for a SWITCH without an anchor | New fixed line `lines.fallback_switch` in `policy.yaml` ("Let's move on to $topic. …"); fallback turns have no key points |
| E-7 | `running_summary` | Built in code from older answer summaries every `summary_every` exchanges; no extra LLM call |
| E-8 | Empty transcript | `dont_know` analysis with no LLM call |
| E-9 | LLM's `rung`/`difficulty` in `WrittenTurn` | Ignored; the policy's rung and the controller's difficulty are used |
| E-10 | LangGraph's msgpack deserialisation warning ("will be blocked") | Explicit `allowed_msgpack_modules` for every model in `events`, `schemas`, `records`, `logic.policy` |
| E-11 | `parse_inputs` provider down | `provider_unavailable` (setup fails); other nodes use their safe defaults on `ProviderError` |
| E-12 | CLI report location | `reports/report-<id>.json` (git-ignored); `--out` to change |

## 4. Live checks added

L-7 (CLI with real providers) and L-8 (`pg` engine tests) in `LIVE-CHECKS.md`.

## 5. Not done (by scope)

- Real-provider CLI run, Postgres runs (owner).
- Prompt quality is untested against Qwen3; the fake brain only proves the wiring.
