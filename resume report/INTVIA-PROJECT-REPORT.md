# Intvia: Full Project Report

As of 2026-11-30 · Author: Krish Dhama

Intvia is a free, voice-first AI mock interviewer for software roles (Intern, SDE-1, SDE-2). A candidate uploads a resume and a job description, talks through a 30-minute adaptive interview, and gets an evidence-based report. It runs on free tiers ($0/month) and never uploads the candidate's video.

**Headline result:** turning off the LLM's hidden reasoning cut median reply time from **7.93 s to 1.11 s (86% faster)** and output tokens from **336 to 14 (96% fewer)**, measured on Cloudflare Workers AI.

How to read the numbers:

- **Measured** = a real run (tests, Cloudflare calls) in this repo.
- **Estimate** = a design-document calculation, not yet measured.

---

## 1. The problem and the approach

| | |
|---|---|
| Problem | Mock interviews are expensive, scripted, and rarely adapt to what the candidate actually says |
| Approach | An LLM analyses each answer; a deterministic code policy picks the next move, so the interview is consistent and testable |
| Constraint | $0/month hosting and AI; video never leaves the browser |
| Timeline | 2026-11-20 to 2026-11-30, 8 phases (P0 to P6), 37+ commits |

---

## 2. Tech stack: what, how, why

| Technology | How it is used | Why this one |
|---|---|---|
| **Python 3.12 + uv** | Backend engine and API, locked workspace | Best PDF/DOCX and LLM tooling; uv gives fast, reproducible installs |
| **LangGraph (StateGraph)** | One graph runs the whole interview: parse inputs, plan agenda, transcribe, analyse, score, choose move, write question, speak, report | `interrupt()` pauses while the candidate talks; checkpointing resumes after a server restart |
| **Pydantic v2** | Schemas for every LLM output, turn record and the report | LLM JSON is validated in code before it is trusted |
| **FastAPI** | Thin HTTP layer over the engine: routes, per-IP limits, quota guard, 15 error codes | Keeps web concerns out of interview logic; OpenAPI spec for free |
| **Cloudflare Workers AI** | All model calls over REST | Free daily allocation (10,000 neurons); no GPU to manage |
| ↳ Gemma 4 26B-A4B (LLM) | Answer analysis, question writing, report narrative | Mixture-of-experts, ~4B active parameters: fast and cheap. Replaced Qwen3-30B after Cloudflare retired it |
| ↳ Whisper large-v3-turbo (STT) | Transcribes each spoken answer | Accurate on technical vocabulary with an `initial_prompt` hint |
| ↳ Deepgram Aura-2 (TTS) | Speaks the interviewer's lines | The only English voice left after MeloTTS was retired |
| **Neon Postgres** | Sessions, reports, quota counters, LangGraph checkpoints, turn audio | Free 1 GB; survives restarts (local SQLite would be wiped on Render) |
| **Render (Docker)** | Backend hosting (planned) | Free Python host; Cloudflare Workers' 10 ms CPU limit is too small, Hugging Face Spaces went paid |
| **React 18 + TypeScript + Vite** | Frontend: 9 pages (landing, consent, device check, setup, interview room, report, privacy) | Typed, fast builds, static deploy |
| **Cloudflare Pages** | Frontend hosting + pre-voiced clips (planned) | Free CDN hosting |
| **MediaPipe Face/Pose (WASM)** | Body-language metrics in the browser | Video never leaves the device; only numbers are sent |
| **Web Speech API (on-device only)** | Live partial transcripts, end-of-turn detection | `processLocally = true`, so no audio goes to an unnamed third party |
| **PyMuPDF, python-docx** | Resume parsing in memory | Never saved or executed; magic-byte checks on upload |
| **pytest, vitest, mypy --strict, ruff, pre-commit** | Quality gates on every change | 100% branch coverage on decision logic |
| **GitHub Actions** | CI for Python and frontend | Every branch runs lint, types and tests |

---

## 3. Architecture

```
Browser (React)                          Render (Docker)                        Cloudflare Workers AI
 ├─ pages + interview room ──HTTPS──►  FastAPI (limits, quota) ──►            ├─ Gemma 4   (LLM)
 ├─ silence timers, typed fallback      InterviewEngine (LangGraph) ──REST──►  ├─ Whisper   (STT)
 ├─ MediaPipe (numbers only)            logic/ (pure: scoring, policy)         └─ Aura-2    (TTS)
 └─ on-device speech partials           providers/ (llm, stt, tts)
                                              │
                                        Neon Postgres (sessions, quota, checkpoints, audio)
```

Only audio, text and numbers cross from the browser. The webcam feed never does.

---

## 4. What was built, by phase

| Phase | What was built | Tests passing (measured) |
|---|---|---|
| P0 Tooling | uv workspace, ruff, mypy strict, pre-commit, CI | — |
| P2 Pure logic | Signal scoring, next-move policy, difficulty controller, silence plans, agenda, timing | 194 · 100% branch coverage |
| P3a Schemas + report | Pydantic records, config loader, report builder | 287 |
| P1 Providers + quota | Workers AI client (LLM, STT, TTS) with retries, neuron meter, daily quota guard | 342 |
| P3b Graph engine + CLI | LangGraph wiring, `InterviewEngine`, terminal interview | 390 |
| P4 Simulator | Offline simulator: 6 personas × 3 levels, golden answer set | 404 |
| P5 HTTP API | FastAPI routes, per-IP limits, 15 error codes, OpenAPI, Dockerfile | 425 |
| P6 Frontend | Design system, 9 pages with mock data, interview-room state machine, typed API client | 45 (vitest) |

**Key features**

- **Adaptive questioning:** each answer is scored on knowledge, communication, latency and fluency; a pure function picks one of **10 moves** (deepen, probe, challenge, scaffold, lateral, clarify, nudge, repeat, switch, wrap).
- **Difficulty controller:** mean performance of the last 4 answers, 2-answer cooldown.
- **Grounded follow-ups:** every same-topic question must quote a verbatim hook from the candidate's last answer, checked in code.
- **Silence handling:** each question ships with a silence plan (nudge, rephrase, move on) the browser runs to the second.
- **Evidence-based report:** scores computed in code; the LLM writes only the narrative (3 strengths, 3 improvements, 5 to 8 study items).
- **Privacy:** no video upload, IPs stored only as salted daily hashes, reports expire in 24 h.

---

## 5. Real measured improvements (before → after)

All measured on Cloudflare Workers AI on 2026-11-30 unless noted.

| # | What I changed | How | Before | After | Change |
|---|---|---|---|---|---|
| 1 | **LLM reply time** | Disabled Gemma 4's hidden reasoning (`chat_template_kwargs.enable_thinking = false`); 8 paired runs | 7.93 s median (6.28 s best) | 1.11 s median (0.85 s best) | **86% faster** |
| 2 | **LLM output tokens (= cost)** | Same switch; the model stopped writing ~1,000 characters of hidden reasoning per reply | 336 tokens median | 14 tokens median | **96% fewer** |
| 3 | **Retired AI models** | Found 410 errors, listed live models via the Cloudflare API, swapped to Gemma 4 + Aura-2 through config and a small provider change | 0 of 3 model checks passing (HTTP 410) | 3 of 3 passing | **App works again** |
| 4 | **Test suite speed** | Offline tests were reading the developer's real `.env` and calling Cloudflare; added one shared fixture that blocks it | 401 s, spending real AI quota | ~16 s, zero network calls | **96% faster, 0 accidental API calls** |
| 5 | **Silence and control replies** | Code policy handles them with no LLM call (design rule, tested) | Would need an LLM call (~1.1 s+) | ≤ 1 s, 0 neurons | No AI cost |
| 6 | **Fixed interviewer lines** | 15 lines pre-voiced once at build time | Text-to-speech on every use | Instant playback, 0 neurons per use | **100% of fixed-line cost removed** |

**Smoke test after the fix (measured):** LLM 1.84 s, text-to-speech 3.78 s (32,544-byte MP3), speech-to-text 1.02 s with an exact transcript.

---

## 6. Other numbers

| Metric | Value | Type |
|---|---|---|
| Running cost | $0/month | Design |
| Cost per interview | ~2,340 neurons → ~4 interviews/day on the free 10,000 | Estimate |
| Automated tests | 425 Python + 45 frontend = **470 passing, 0 failing** | Measured |
| Backend coverage | 96% (2,978 statements, 486 branches) | Measured |
| Decision-logic coverage | 100% branch (623 statements, 220 branches) | Measured |
| Type safety | mypy --strict clean on 106 source files | Measured |
| Code size | ~5,650 lines Python, ~3,730 lines Python tests, ~2,900 lines TypeScript/CSS | Measured |
| File size rule | No file over 300 lines | Measured |
| Simulator | 18 persona × level runs, 16 pass every check | Measured (offline) |
| Adaptive behaviour | Confidently-wrong persona: 19 to 24 challenge questions per run; strong persona reaches difficulty 5 at SDE-2 and is still interviewing at minute 28 | Measured (offline) |
| Silent candidate | Interview ends at ~12 min (finding G-2) | Measured (offline) |
| API error codes | 15 typed codes | Measured |
| Privacy | 0 bytes of video uploaded; raw IPs never stored | Design + tests |
| Architecture decisions logged | 11 (D-001 to D-011) | Repo |

---

## 7. Problems faced and how they were solved

| Problem | How I solved it | Result |
|---|---|---|
| Cloudflare **retired both the LLM and the voice model** (HTTP 410 Gone) | Queried the account's live model list (25 text, 3 voice, 4 speech models), tested request shapes, switched by config | All 3 model checks pass |
| **Gemma 4 thinks before answering**: one call used all 50 tokens on hidden reasoning and returned an empty answer | Tested 4 switches; only `enable_thinking: false` worked (`reasoning_effort` did nothing) | 86% faster, 96% fewer tokens |
| **Tests leaked real API keys**: "no keys" tests read `.env`, ran real scripts and used up the free daily quota (error 4006) | Root-cause fix in one shared `conftest.py` fixture, not per test | 401 s → ~16 s, no network |
| Aura-2 rejected the old voice request (`missing field text`) | Read the error, changed the payload from `{prompt, lang}` to `{text}` | Valid MP3 in 1.75 s |
| **Free-tier compute**: Workers allow 10 ms CPU per request | Workers AI only for inference; Python engine on Render's free Docker tier | Fits the free plan |
| **Ephemeral disk** on Render | All state in Neon Postgres; clips baked into the Docker image | State survives restarts |
| **Tight AI budget** (10,000 neurons/day) | Per-call neuron meter, start guard (≥ 2,500 left), reserve for running interviews | ~4 interviews/day (estimate) |
| **LLM inconsistency** | Pydantic validation; scores and moves computed in code; golden answer set | 100% branch-tested decisions |
| **Hallucinated follow-ups** | Hook must be a verbatim substring of the last answer; re-ask on failure | Every follow-up is grounded |
| **Silence timing over a slow network** | Each question ships its own silence plan; browser runs the timers | Nudges on time, no socket needed |
| **No real candidates to test with** | Offline simulator with 6 personas (strong, average, nervous, rambling, silent, confidently wrong) | Found policy gap G-1 |
| **Policy gap G-1**: a nervous but correct candidate never got harder questions (P = 0.6K + 0.4C can't reach 0.75 when C ≈ 0.4) | Pinned it as a known-gap test and logged 3 fix options instead of silently retuning | Decision recorded (D-010) |
| **Windows encoding bug**: README showed a blank first line | Traced to PowerShell 5.1 writing UTF-16 with a BOM; enforced UTF-8 in `.editorconfig` / `.gitattributes` | Fixed at the source |

---

## 8. Open problem (honest)

- **A full interview turn is too slow.** At real prompt size (~3.5k-token analysis + ~2.5k-token question writing + speech), 2 measured turns took **42.0 s and 30.2 s**; the 3rd timed out in speech-to-text. The target is 6 s.
- **Not yet known:** which stage is slow. The free daily quota ran out before the per-stage breakdown could run.
- **Next:** measure each stage, then trim context and output length, and re-measure. That gives the next before/after number.

---

## 9. Not done yet

- Not deployed: backend not on Render, frontend not on Cloudflare Pages.
- Frontend still uses mock data; it is not wired to the real API.
- Neon database not created; the app runs in memory locally.
- Real cost per interview not measured (only the ~2,340-neuron estimate).

---

## 10. Resume bullets

**Intvia: AI Voice Mock Interviewer** | Python, LangGraph, FastAPI, React, TypeScript, PostgreSQL, Cloudflare Workers AI

- Built a voice-first AI mock interviewer that runs a 30-minute adaptive technical interview from a resume and job description, on $0/month free-tier infrastructure.
- Cut median LLM response time **86% (7.93 s → 1.11 s)** and output tokens **96% (336 → 14)** by disabling the model's hidden reasoning, measured over 8 paired runs.
- Designed a LangGraph state-machine engine with Postgres checkpointing, so interviews pause on candidate speech and resume after server restarts.
- Replaced LLM-driven question selection with a deterministic 10-move policy and difficulty controller at **100% branch coverage (220 branches)**.
- Migrated off 2 retired Cloudflare models (Qwen3, MeloTTS) to Gemma 4 and Deepgram Aura-2 through config, restoring 3/3 model checks.
- Fixed a test-isolation bug that leaked real API keys into offline tests, making the suite **96% faster (401 s → 16 s)** with zero accidental API calls.
- Built an offline simulator of 6 candidate personas across 3 levels (18 runs) that exposed a scoring gap blocking nervous-but-correct candidates.
- Shipped **470 automated tests** (pytest, vitest) at 96% backend coverage, with mypy --strict on 106 files and CI on GitHub Actions.
- Kept video fully in the browser with MediaPipe and on-device speech recognition; stored only salted IP hashes; 15 typed API error codes with fallbacks for every AI provider.
