# How to use this report (for the human)

1. Copy this **whole file** into the AI (ChatGPT, Claude, Gemini…).
2. Fill the 2 blanks in the prompt below: target role, and the job description (or write "none").
3. Send it. Check every number it gives you against **section 11** before you paste anything into your resume.

---

# PROMPT FOR THE AI (read this first)

You are an expert technical resume writer for software engineering roles. Below is a full, fact-checked report on a project I built, called Intvia. Use it to write the project section of my resume.

**Target role:** `<e.g. SDE-1 / Backend Intern / AI Engineer>`
**Job description:** `<paste it here, or write "none">`

**Rules (follow all of them):**

1. **Use only facts from this report.** Never invent numbers, users, traffic, revenue, teams or deployments.
2. **Number types matter.** Each number in the report is labelled:
   - **Measured:** use freely.
   - **Derived / Estimate:** use only with the word "estimated" (e.g. "an estimated 16% lower AI cost"), or leave it out.
3. **Do not claim** that the app is deployed or in production, that it has real users, or that the interview runs "in real time" / "with low latency". It is not deployed, the frontend uses mock data, and a full turn still takes 30–42 s (section 9).
4. **Bullet format:** strong past-tense action verb + what I built or changed + how + a measurable result. One line, at most two (about 25 words). No "I", no "responsible for", no filler words.
5. **Every bullet carries at least one number.** Lead with the strongest ones: 86% faster LLM replies, 96% fewer output tokens, 96% faster test suite, 100% branch coverage, 484 tests, 3/3 models restored, $0/month.
6. **Tailor to the job description** if one is given: pick the bullets whose skills match it and reuse its exact keywords (e.g. "REST API", "LLM", "PostgreSQL", "CI/CD") where the report supports them. If none is given, aim at a general backend / AI engineering role.
7. Keep technology names exactly as written (LangGraph, FastAPI, Cloudflare Workers AI, Neon Postgres, Pydantic, React, TypeScript).

**Give me this output:**

1. **Project heading line:** `Intvia: AI Voice Mock Interviewer | <5–7 technologies most relevant to the role>`
2. **4 bullets** for a one-page resume, strongest first.
3. **6 bullets** for a longer resume.
4. **Skills keywords** (10–15) from this project to add to my Skills section, matched to the job description if one was given.
5. **Number check:** a table listing every number you used, its type (Measured / Estimate), and the report section it came from.
6. **3 interview talking points:** short problem → action → result stories from section 8 that I should be ready to explain.

Ask me before you go beyond these rules. The report starts below.

---

# Intvia: Full Project Report

As of 2026-11-30 · Author: Krish Dhama

Intvia is a free, voice-first AI mock interviewer for software roles (Intern, SDE-1, SDE-2). A candidate uploads a resume and a job description, talks through a 30-minute adaptive interview, and gets an evidence-based report. It runs on free tiers ($0/month) and never uploads the candidate's video.

**Headline results (all measured):**

- **LLM reply time 7.93 s → 1.11 s median (86% faster, 7.1×)** and **output tokens 336 → 14 (96% fewer, 24×)** by turning off the model's hidden reasoning.
- **Offline test suite 401 s → 16.5 s (96% faster)** and **0 accidental paid-API calls**, from an 8-line test-isolation fix.
- **3 of 3 AI models back online** after Cloudflare retired 2 of them, with a 6-file change.
- **484 automated tests**, **100% branch coverage** on all decision logic (220 branches), **96%** on the backend.

How to read the numbers:

- **Measured** = a real run in this repo: tests, coverage, Cloudflare calls, files on disk.
- **Derived** = arithmetic on measured numbers. The formula is shown.
- **Estimate** = a design-document calculation, not yet measured.

---

## 1. The problem and the approach

| | |
|---|---|
| Problem | Candidates practising alone have two poor options. Question lists never ask a follow-up or push back. Human mock interviews cost money and are hard to schedule. Neither adapts to the candidate's resume, the job description (JD) and the level |
| Users | Students and early-to-mid-career engineers (Intern, SDE-1, SDE-2) on desktop Chrome or Edge |
| Approach | The LLM reads each answer and writes the next question. A deterministic code policy decides what happens next (go deeper, push back, help, switch topic). So the interview adapts, but stays consistent and testable |
| Constraints | $0/month for hosting and AI; webcam video never leaves the browser; all data deleted within 24 h; no accounts |
| Scope | 53 functional and 14 non-functional requirements (PRD v1.1); a 1,800-line technical design |
| Timeline | Design docs 25 Nov 2026; build 26–30 Nov 2026 (5 days); 8 phases (P0–P6); 41 commits on 12 branches |

---

## 2. End to end: how one interview runs

1. **Setup (target ≤ 20 s).** The browser uploads resume, JD and level. FastAPI checks size, file magic bytes, the per-IP limit and the daily AI quota. Then the LangGraph engine runs `parse_inputs` (PyMuPDF / python-docx, in memory), `analyze_fit` (LLM: skill fit, and "is this a software role?") and `build_agenda` (the LLM drafts topics; code checks budgets and priorities).
2. **Greeting.** A pre-voiced clip plays at once. 0 AI calls.
3. **Each answer.**
   - `transcribe`: Whisper turns the audio into text.
   - `analyze_answer`: Gemma 4 returns JSON; Pydantic validates it.
   - `score_signals` (code): knowledge K, communication C, latency, fluency; performance P = 0.6K + 0.4C.
   - `choose_move` (code): 1 of 10 moves, plus the difficulty controller.
   - `write_turn`: Gemma 4 writes the next question. It must quote a phrase from the candidate's answer word for word, and code checks that.
   - `speak`: Aura-2 voices it. `listen`: LangGraph `interrupt()` pauses until the next event.
4. **Silence.** Each question ships with its own silence plan. The browser runs the timers: think time 6 s + 2 s per difficulty level (max 16 s), then a nudge, a rephrase, and a move to a new topic. 0 LLM calls.
5. **Close.** With ≤ 2 min left the policy picks WRAP. The closing clip plays, and the report runs in the background, so the closing line does not wait up to 60 s for it.
6. **Report.** All scores are computed in code. The LLM writes only the narrative: 3 strengths, 3 improvements, 5–8 study items. Deleted after 24 h.

Per answered turn: **2 LLM calls + 1 speech-to-text + 1 text-to-speech**. Silence, repeat and skip turns: **0 LLM calls**.

---

## 3. Tech stack: what, how, why

| Technology | How it is used | Why this one |
|---|---|---|
| **Python 3.12 + uv** | Backend engine and API in one locked workspace | Best PDF/DOCX and LLM tooling; uv gives fast, reproducible installs |
| **LangGraph (StateGraph)** | One graph of 15 nodes runs the whole interview, from parsing inputs to the report | `interrupt()` pauses while the candidate talks; checkpointing resumes after a server restart |
| **Pydantic v2** | Schemas for every LLM output, turn record and the report | LLM JSON is validated in code before it is trusted |
| **FastAPI** | Thin HTTP layer: 7 routes, per-IP limits, quota guard, typed error codes | Keeps web concerns out of interview logic; OpenAPI spec for free |
| **Cloudflare Workers AI** | All model calls over REST | Free daily allocation of 10,000 neurons; no GPU to manage |
| ↳ Gemma 4 26B-A4B (LLM) | Answer analysis, question writing, report narrative | Mixture-of-experts with ~4B active parameters: fast and cheap. Replaced Qwen3-30B after Cloudflare retired it |
| ↳ Whisper large-v3-turbo (STT) | Transcribes each spoken answer | Accurate on technical words with an `initial_prompt` hint |
| ↳ Deepgram Aura-2 (TTS) | Speaks the interviewer's lines | The only English voice left after MeloTTS was retired |
| **Neon Postgres** | Sessions, reports, quota counters, LangGraph checkpoints, turn audio | Free 1 GB; survives restarts (local SQLite would be wiped on Render) |
| **Render (Docker)** | Backend hosting (planned) | Free Python host. Cloudflare Workers' 10 ms CPU limit is too small; Hugging Face Docker Spaces now need a paid plan |
| **React 18 + TypeScript + Vite + Tailwind** | Frontend: 10 routes, 9 page files, a design system, the interview-room state machine | Typed, fast builds, static deploy. A 40-line router instead of React Router, so no new dependency |
| **Cloudflare Pages** | Frontend hosting and pre-voiced clips (planned) | Free CDN hosting |
| **MediaPipe Face/Pose (WASM)** | Body-language metrics in the browser | Video never leaves the device; only numbers are sent |
| **Web Speech API (on-device only)** | Live captions and end-of-turn detection | `processLocally = true`, so no audio goes to an unnamed third party |
| **PyMuPDF, python-docx** | Resume parsing in memory | Never saved or executed; magic-byte checks on upload |
| **pytest, vitest, mypy --strict, ruff, pre-commit** | Quality gates on every change | 100% branch coverage enforced on decision logic in CI |
| **GitHub Actions** | CI for Python (with a Postgres 16 service) and the frontend | Every branch runs lint, types and tests |

---

## 4. Architecture

```
Browser (React)                          Render (Docker)                        Cloudflare Workers AI
 ├─ pages + interview room ──HTTPS──►  FastAPI (limits, quota) ──►            ├─ Gemma 4   (LLM)
 ├─ silence timers, typed fallback      InterviewEngine (LangGraph) ──REST──►  ├─ Whisper   (STT)
 ├─ MediaPipe (numbers only)            logic/ (pure: scoring, policy)         └─ Aura-2    (TTS)
 └─ on-device speech partials           providers/ (llm, stt, tts)
                                              │
                                        Neon Postgres (sessions, quota, checkpoints, audio)
```

Only audio, text and numbers leave the browser. The webcam feed never does.

**Design rule:** every `if` that changes interview behaviour lives in `logic/`, as pure functions. The LLM never picks the next move, the difficulty or a score.

---

## 5. What was built, by phase

| Phase | Branch | What was built | Tests passing (measured) |
|---|---|---|---|
| P0 Tooling | `phase/P0-repo-tooling` | uv workspace, ruff, mypy strict, pre-commit, CI, `.env` commit blocker | 6 |
| P2 Pure logic | `phase/P2-pure-logic` | Signal scoring, next-move policy, difficulty controller, silence plans, timing | 192 · 100% branch coverage |
| P3a Schemas + report | `phase/P3a-schemas-config` | Pydantic records, config loader, report builder, validators | 287 |
| P1 Providers + quota | `phase/P1-providers-quota` | Workers AI client (LLM, STT, TTS) with retries, neuron meter, daily quota guard, DB migrations | 342 |
| P3b Graph engine + CLI | `phase/P3b-graph-engine-cli` | LangGraph wiring (15 nodes), `InterviewEngine`, terminal interview | 390 |
| P4 Simulator | `phase/P4-simulator-golden` | Offline simulator: 6 personas × 3 levels, golden answer set | 404 |
| P5 HTTP API | `phase/P5-api` | FastAPI routes, per-IP limits, error envelope, OpenAPI, Dockerfile; later the model switch | 424 → 425 |
| P6 Frontend | `phase/P6-frontend-mock` | Design system, 10 routes with mock data, interview-room state machine, typed API client | 45 (vitest) |

**Key features**

- **Adaptive questioning:** each answer is scored on knowledge, communication, latency and fluency. A pure function picks one of **10 moves**: deepen, probe, challenge, scaffold, lateral, clarify, nudge, repeat, switch, wrap.
- **Difficulty controller:** mean performance of the last 4 answers; raise above 0.70, lower below 0.55; at most one change every 2 answers.
- **Grounded follow-ups:** every same-topic question must quote a 2–12-word phrase from the candidate's last answer, checked in code.
- **Silence handling:** each question ships with a silence plan (nudge, rephrase, move on) that the browser runs to the second.
- **Evidence-based report:** 5 scored dimensions (correctness 30%, depth 25%, problem solving 15%, communication 15%, ownership 15%), computed in code. The LLM writes only the narrative.
- **Resilience:** every LLM node has a safe default. Invalid JSON gets 1 re-ask, then the default. API calls retry 429/503 with 1 s and 2 s backoff, 3 attempts, 20 s timeout. If STT fails the browser transcript or a typed box is used; if TTS fails the text still shows.
- **Privacy:** no video upload; IPs stored only as salted 64-character daily hashes; resume parsed in memory; reports expire in 24 h; logs drop transcripts, resume text, IPs and audio.

---

## 6. Measured improvements (before → after)

All measured on Cloudflare Workers AI or this machine on 2026-11-30, unless noted.

| # | What changed | How | Before | After | Change |
|---|---|---|---|---|---|
| 1 | **LLM reply time** | Turned off Gemma 4's hidden reasoning (`chat_template_kwargs.enable_thinking = false`); 8 paired runs | 7.93 s median (best 6.28 s) | 1.11 s median (best 0.85 s) | **86% faster (7.1×)** |
| 2 | **LLM output tokens (= output cost)** | Same switch. The model stopped writing ~940–990 characters of hidden reasoning per reply | 336 tokens median | 14 tokens median | **96% fewer (24×)** |
| 3 | **Retired AI models** | Got HTTP 410 errors; listed the account's live models through the Cloudflare API (25 text, 3 voice, 4 speech); switched to Gemma 4 + Aura-2 in a 6-file change (+32 / −22 lines) | 0 of 3 model checks passing | 3 of 3 passing | **App works again** |
| 4 | **Offline test suite time** | Offline tests were reading the developer's real `.env` and calling Cloudflare. One 8-line shared fixture blocks that | 401.5 s, 5 failing, spending real AI quota | 16.5 s, 0 failing, 0 network calls | **96% faster (24×)** |
| 5 | **Fixed interviewer lines** | 15 lines (36.4 s of audio, 218 KB total) voiced once at build time and shipped as MP3s | Text-to-speech on every use: 1.75–3.78 s per call (measured) | Instant playback from disk, 0 neurons per use | **100% of per-use TTS cost and wait removed** |
| 6 | **Silence and control turns** | The code policy answers nudges, repeats and skips without calling the LLM (tested) | Would need an LLM call (≥ 1.1 s) | 0 LLM and 0 TTS calls | **100% of AI cost removed on those turns** |
| 7 | **Policy tuning runs** | Built a rule-based offline simulator instead of LLM-driven personas | ~30,600 neurons per 18-run sweep, about 3 days of free quota (estimate, master plan) | 0 neurons; runs in CI | **100% of sweep cost removed** |
| 8 | **Report wait at the end** | Report generation moved behind a LangGraph `report_gate` and runs in the background | Closing line would wait up to 60 s for the report | Closing line returns at once | **Off the critical path** |

**Smoke test after the model switch (measured):** LLM 1.84 s, text-to-speech 3.78 s (32,544-byte MP3), speech-to-text 1.02 s with an exact transcript. All three checks together cost 7.53 neurons.

**Re-run on 2026-11-30 (this audit):** the suite took 31–34 s without coverage while other jobs were running on the machine. That is still **92% faster** than 401.5 s.

### 6.1 What the thinking switch means per interview (derived)

| Effect | Formula | Result |
|---|---|---|
| Model wait removed per answered turn | 2 LLM calls × (7.93 − 1.11 s) | **~13.6 s per turn** |
| Model wait removed per interview | 46 LLM calls (22 analysis + 24 writing, TDD budget) × 6.82 s | **~5.2 min per interview** |
| Hidden tokens avoided per interview | 46 × (336 − 14) | **~14,800 tokens** |
| Neurons saved per interview | 14,812 tokens × 30,475 neurons per 1M output tokens | **~451 neurons, 16% of the per-interview cost** (2,791 → 2,340) |
| Interviews per day on the free 10,000 neurons | 10,000 / 2,791 vs 10,000 / 2,340 | **3.6 → 4.3 interviews/day (+19%)** |
| Output-token cost of one LLM call | 336 vs 14 tokens × 30,475 per 1M | **10.2 → 0.43 neurons** |

**Why pre-voiced clips are required (derived):** the product target is an acknowledgement ≤ 300 ms after the candidate stops. The fastest text-to-speech call measured was 1.75 s, which is 5.8× over. A local clip is the only way to meet it.

**Caveats:** the thinking on/off runs used a short prompt; the per-interview rows assume the same saving at full prompt size, which is not yet measured. The neuron rates in `policy.yaml` are the previous model's (Qwen3) and need re-measuring for Gemma 4.

---

## 7. Other numbers

| Metric | Value | Type |
|---|---|---|
| Running cost | $0/month (Cloudflare, Render, Neon free tiers) | Design |
| Cost per interview | ~2,340 neurons → ~4 interviews/day on the free 10,000 | Estimate |
| Automated tests | **484**: 425 pytest (API branch) + 14 simulator/golden (P4 branch) + 45 vitest (frontend branch); 0 failing | Measured |
| Opt-in live tests | 21 more (3 real-provider + 18 golden-set LLM checks), run on demand | Measured |
| Backend coverage | 96% (2,977 statements, 486 branches); most of the rest is Postgres-only code run by `-m pg` | Measured |
| Decision-logic coverage | 100% branch (623 statements, 220 branches), enforced in CI | Measured |
| Cloudflare client coverage | 100% (`workers_ai.py`: retries, timeouts, quota errors, bad JSON) | Measured |
| Type safety | mypy --strict clean on 106 source files; TypeScript strict | Measured |
| Code size | 5,910 lines Python app (engine 4,476, API 825, scripts 272, simulator 337); 3,886 lines Python tests; 2,891 lines TypeScript/CSS + 450 lines frontend tests | Measured |
| Prompts and config | 9 versioned prompt files (162 lines); 233 lines of YAML policy | Measured |
| File size rule | No source file over 300 lines (largest: 297) | Measured |
| Frontend bundle | 188 kB JS (60 kB gzipped), 20 kB CSS | Measured (P6 build) |
| Accessibility | 18 tests check WCAG AA contrast (4.5:1) for every text/background pair | Measured |
| LangGraph | 15 nodes; 10 interviewer moves; 9 prompt files | Repo |
| API | 7 routes; 14 HTTP error codes + 2 setup-failure codes, one error envelope | Repo |
| Simulator | 18 persona × level runs, 16 pass every check | Measured (offline) |
| Adaptive behaviour | Confidently-wrong persona gets 19–24 challenge questions per run; strong persona reaches difficulty 5 at SDE-2 and is still interviewing at minute 28 | Measured (offline) |
| Silent candidate | Interview ends at ~12 min (finding G-2) | Measured (offline) |
| Pre-voiced clips | 15 MP3s, 36.4 s of audio, 218 KB, 48 kbps | Measured |
| Privacy | 0 bytes of video uploaded; raw IPs never stored; 0 audio bytes in any checkpoint (tested) | Design + tests |
| Architecture decisions logged | 12 (D-001 to D-012) | Repo |

---

## 8. Problems faced and how they were solved

| Problem | How I solved it | Result |
|---|---|---|
| Cloudflare **retired both the LLM and the voice model** (HTTP 410 Gone) | Listed the account's live models (25 text, 3 voice, 4 speech), tested request shapes, switched by config plus a small provider change | 3 of 3 checks pass; 6 files changed |
| **Gemma 4 thinks before answering.** One call spent its whole 50-token budget on hidden reasoning and returned an empty answer | Tested 4 switches. `reasoning_effort: none` still reasoned (935 characters, 42.97 s). Only `enable_thinking: false` worked | 86% faster, 96% fewer tokens |
| **Tests leaked real API keys.** "No keys" tests read `.env`, ran the real scripts and used up the free daily quota (error 4006) | Root-cause fix in one shared `conftest.py` fixture, not per test | 401.5 s → 16.5 s; 5 failures → 0; no network |
| Aura-2 rejected the old voice request (`missing field text`) | Read the error; changed the payload from `{prompt, lang}` to `{text}` | Valid MP3 in 1.75 s |
| **Free-tier compute:** Cloudflare Workers allow 10 ms CPU per request | Workers AI only for inference; the Python engine on Render's free Docker tier | Fits the free plan |
| **Ephemeral disk** on Render | All state in Neon Postgres; clips baked into the Docker image | State survives restarts |
| **Tight AI budget** (10,000 neurons/day) | Per-call neuron meter, a start guard (≥ 2,500 left), a reserve for running interviews, counters pruned after 7 days | ~4 interviews/day (estimate) |
| **LLM inconsistency** | Pydantic validation, 1 re-ask, then a safe default; scores and moves computed in code; golden answer set | 100% branch-tested decisions |
| **Hallucinated follow-ups** | The quoted phrase must appear word for word in the last answer; re-ask on failure, then a fixed fallback question | Every follow-up is grounded |
| **Prompt injection** from resume or JD text | Untrusted text is wrapped in per-call random delimiters, and anything that looks like a delimiter is stripped first | Candidate text can't close the data block |
| **Unsafe checkpoint decoding** (LangGraph warned it would block unknown types) | Explicit allowlist of Intvia's own models for checkpoint decoding | No arbitrary types loaded from the database |
| **Neon's 1 GB limit** for checkpoints | Audio kept out of LangGraph state, stored separately and deleted with the session | Tested: 0 audio bytes in any checkpoint |
| **Silence timing over a slow network** | Each question ships its own silence plan; the browser runs the timers | Nudges on time, no socket needed |
| **Quota attribution** with shared provider clients | A `ContextVar` set around every engine call tags usage with the right session | Per-session neuron counts without per-session clients |
| **No real candidates to test with** | Offline simulator with 6 personas (strong, average, nervous, rambling, silent, confidently wrong) × 3 levels | Found policy gap G-1 at 0 neurons |
| **Policy gap G-1:** a nervous but correct candidate never got harder questions (P = 0.6K + 0.4C can't reach 0.75 when C ≈ 0.4) | Pinned it as a known-gap test and logged 3 fix options instead of silently retuning | Decision recorded (D-010) |
| **Design colours failed accessibility** (green and red text on light background) | Darker text shades (#2E6F3E, #B83232); bars keep the lighter colours; contrast checked in tests | All 18 contrast pairs pass WCAG AA |
| **Tooling conflict:** TypeScript 7 broke typescript-eslint's supported range | Pinned TypeScript 6.0.3 and logged when to revisit | Lint and typecheck green |
| **Windows encoding bug:** README showed a blank first line | Traced to PowerShell 5.1 writing UTF-16 with a BOM; enforced UTF-8 in `.editorconfig` / `.gitattributes` | Fixed at the source |

---

## 9. Open problems (honest)

- **A full interview turn is too slow.** At real prompt size (~3.5k-token analysis + ~2.5k-token question writing + speech), 2 measured turns took **42.0 s and 30.2 s**; the 3rd timed out in speech-to-text. The target is 6 s.
- **Tail latency.** In the 8 thinking-off runs, 7 took 0.85–1.2 s but one took 40.8 s. A timeout-and-retry budget is needed.
- **Not yet known:** which stage is slow. The free daily quota ran out before the per-stage breakdown could run.
- **Next:** measure each stage, trim context and output length, and re-measure. That gives the next before/after number.
- **Policy findings waiting on a decision:** G-1 (nervous candidates can't be deepened at SDE-1/SDE-2) and G-2 (a silent candidate's interview ends at ~12 min).

---

## 10. Not done yet

- Not deployed: backend not on Render, frontend not on Cloudflare Pages.
- Phase branches are pushed but not merged into `main`; the simulator (P4) and the frontend (P6) sit on their own branches.
- The frontend uses mock data; it is not wired to the real API, microphone, camera or MediaPipe yet.
- Neon database not created; the app runs in memory locally.
- Real cost per interview not measured (only the ~2,340-neuron estimate).

---

## 11. Where each number comes from (for interview questions)

| Number | Source |
|---|---|
| 7.93 s → 1.11 s, 336 → 14 tokens | `docs/DECISIONS.md` D-012; commit `085d90e` |
| 401.5 s → 16.5 s | Test runs before and after commit `881c65e` (8 lines in `conftest.py`) |
| 3 of 3 models, 25/3/4 live models | Smoke test and Cloudflare `ai/models/search`, D-012 |
| 1.84 s / 3.78 s / 1.02 s, 7.53 neurons | `engine/scripts/smoke.py all` after the switch |
| 42.0 s / 30.2 s turns | `engine/scripts/latency_probe.py`, D-012 "Open" |
| 15 clips, 36.4 s, 218 KB | `engine/assets/clips/` (MP3 headers) |
| 425 tests, 96% coverage, 100% logic | `uv run pytest` on `phase/P5-api` |
| 404 and 18 simulator runs | `docs/plan/P4-REPORT.md` on `phase/P4-simulator-golden` |
| 45 vitest, bundle size | `docs/plan/P6-REPORT.md` on `phase/P6-frontend-mock` |
| ~2,340 neurons per interview | TDD §8 (estimate) |
| ~30,600 neurons per LLM sweep | Master plan risk 4: 18 runs × ~1,700 neurons (estimate) |

---

## 12. Resume bullets

**Intvia: AI Voice Mock Interviewer** | Python, LangGraph, FastAPI, React, TypeScript, PostgreSQL, Cloudflare Workers AI

**Full set (pick what fits):**

- Built a voice-first AI mock interviewer that runs a 30-minute adaptive technical interview from a resume and job description, on $0/month free-tier infrastructure.
- Cut median LLM response time **86% (7.93 s → 1.11 s)** and output tokens **96% (336 → 14)** by disabling the model's hidden reasoning, saving an estimated **~13.6 s per interview turn** and **~16% of AI cost per interview**.
- Designed a 15-node LangGraph state machine with Postgres checkpointing, so interviews pause on candidate speech and resume after server restarts.
- Replaced LLM-driven question selection with a deterministic 10-move policy and difficulty controller at **100% branch coverage (220 branches)**.
- Migrated off 2 retired Cloudflare models (Qwen3, MeloTTS) to Gemma 4 and Deepgram Aura-2 in a 6-file change, restoring **3/3** model checks.
- Pre-voiced 15 fixed interviewer lines at build time, removing **100%** of their per-use text-to-speech cost and a **1.75–3.78 s** wait per line.
- Fixed a test-isolation bug that leaked real API keys into offline tests with an 8-line fixture, making the suite **96% faster (401 s → 16.5 s)** with zero accidental API calls.
- Built an offline simulator of 6 candidate personas across 3 levels (18 runs) at **0 AI cost** (vs ~30k neurons per LLM-driven sweep), which exposed a scoring gap that blocked nervous-but-correct candidates.
- Shipped **484 automated tests** (pytest, vitest) at 96% backend coverage, with mypy --strict on 106 files and CI on GitHub Actions.
- Kept video fully in the browser with MediaPipe and on-device speech recognition, stored only salted IP hashes, and guarded prompts against injection from uploaded resumes.

**Short set (one-page resume):**

- Built a voice-first AI mock interviewer (LangGraph, FastAPI, React, Cloudflare Workers AI) that runs a 30-minute adaptive interview on $0/month infrastructure.
- Cut LLM latency **86% (7.93 s → 1.11 s)** and output tokens **96%** by disabling hidden reasoning; pre-voiced fixed lines to remove **100%** of their speech cost.
- Built a deterministic 10-move interview policy at **100% branch coverage**, backed by **484 tests** and an offline 18-run persona simulator.
- Made the test suite **96% faster (401 s → 16.5 s)** by fixing a bug that leaked real API keys into offline tests.
