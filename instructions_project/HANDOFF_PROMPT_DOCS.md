# Prompt: write the Intvia Sitemap, PRD and Technical Design Doc

> Paste everything below into a new AI chat and attach the two source files listed in "Inputs".

---

You are a senior product manager and staff engineer. Your task is to turn the design work already done for **Intvia** into three clean, consistent project documents.

## Inputs (attached)

1. **`Intvia — Product Requirements (v1).md`**: the working PRD. It covers the product, user flow, interview design, levels, scoring, silence handling, architecture, LangGraph design, API, budget, milestones and risks.
2. **`INTVIA_BUILD_PROMPT.md`**: the engineering brief. It covers the repo layout, engine interface, event contract, graph nodes, state, policy table, simulator and quality bar.

These two files are the **source of truth**. Do not change any decision in them: stack, models, levels, thresholds, timings, scoring weights, scope or non-goals. If the two files disagree, follow `INTVIA_BUILD_PROMPT.md` and list the conflict under "Open issues" in the document concerned. Do not invent features. Where something is genuinely missing, write it as an explicit assumption marked **[ASSUMPTION]**.

## Context in one paragraph (in case an attachment is missing)

Intvia is a free ($0 running cost), voice-first AI mock technical interviewer for software candidates practising alone. The candidate uploads a resume (PDF/DOCX), pastes a job description and picks a level (Intern, SDE-1 or SDE-2). A Python LangGraph engine then runs a 30-minute spoken interview: a resume deep-dive plus concept questions. Each next question is built from the last answer. Knowledge and confidence scores decide whether to deepen, probe, scaffold, challenge or switch topic. Silence is handled with thinking time, nudges, a rephrase, then moving on. Difficulty stays inside the level's band, targeting 55–70% success. The browser runs MediaPipe body-language analysis locally, and no video is uploaded. The candidate gets a level-relative report. Stack: React + Vite + TypeScript on Cloudflare Pages; FastAPI as a thin wrapper over a LangGraph `InterviewEngine` on Hugging Face Spaces; Qwen3-30B-A3B, Whisper-large-v3-turbo and MeloTTS on Cloudflare Workers AI's free tier (~4 interviews/day). There are no accounts, data is deleted within 24 h, and the interview is English only. The backend engine is the core of the product. It is client-agnostic, so a CLI, a candidate simulator and a future Claude Code skill use the same interface.

## Deliverables: three separate Markdown files

### 1. `SITEMAP.md`: the web app's information architecture

- A **Mermaid flowchart** of every page and how users move between them, including error and edge states.
- A **route table**: route, page name, purpose, entry points, exits, main components, data it needs (which API calls), and the states it must handle (loading, error, empty, quota used up, unsupported browser, camera denied, mic denied, backend waking up).
- Cover at least: `/` Landing, `/setup` (resume, JD, level picker), `/consent`, `/check` (device check), `/preparing/:id`, `/interview/:id`, `/report/:id`, `/privacy`, `/about` (how it works) and a 404 page. Add only pages the sources justify; mark any extra page **[ASSUMPTION]**.
- A short **navigation rules** section: what happens on refresh, the back button, or closing the tab mid-interview (10-minute resume window), and after 24 h (report deleted).
- A **requirement link** for each page: the FR IDs from the PRD that it satisfies.

### 2. `PRD.md`: product requirements (the what and why, not the how)

1. Overview and problem statement
2. Target users and 2–3 personas (Intern, SDE-1 and SDE-2 candidates)
3. Goals, non-goals and success metrics (measurable: completion rate, latency, report usefulness, cost)
4. User journeys (end to end, including silence and stuck moments)
5. **Functional requirements**, numbered `FR-01`… and grouped: setup and inputs, levels and calibration, interview behaviour (adaptive questioning, confidence-driven moves, silence and turn-taking, difficulty control, timing), body language, report, privacy and data lifecycle, quota and limits. Each FR gets a priority (Must/Should/Could) and **testable acceptance criteria** (Given/When/Then).
6. **Non-functional requirements**, numbered `NFR-01`…: latency, cost, privacy, security, accessibility, browser support, reliability.
7. Interviewer behaviour spec: the persona, the next-move policy and the silence ladder written as product rules (link to the TDD for the formulas).
8. Report specification (sections and what each shows)
9. Release plan (M0–M6 milestones in product terms), risks and open questions

Keep the formulas and code out of the PRD; reference the TDD for them.

### 3. `TECHNICAL_DESIGN.md`: technical design document (the how)

1. Architecture overview with a **Mermaid component diagram** (browser, FastAPI, LangGraph engine, SQLite, Workers AI)
2. Repository layout and module responsibilities (`engine/`, `api/`, `frontend/`, `simulator/`)
3. **Interview engine**:
    - the `InterviewEngine` interface and event contract (`AnswerEvent`, `SilenceEvent`, `ControlEvent`, `Turn`, `SilencePlan`) as Pydantic model definitions
    - the LangGraph graph as a **Mermaid state diagram**, with each node's inputs, outputs, LLM use and failure handling
    - `InterviewState` and every nested schema (`Topic`, `TopicState`, `Exchange`, `Signals`, `Report`…)
    - signals and formulas (K, A, F, L, S, C, P, topic EMA), the difficulty controller, the next-move policy as a decision table, and the silence plan timings
    - the full contents of `policy.yaml` and `levels.yaml`, including calibration anchors for at least 5 topics × 3 levels
    - a prompt design for each LLM node: purpose, inputs, output schema, guardrails (prompt-injection defence)
4. **A sequence diagram** (Mermaid) for one answered turn and one silence event, browser → API → graph → Workers AI
5. HTTP API spec: every endpoint with request and response schemas, status codes and error codes (an OpenAPI-style YAML block is welcome)
6. Frontend architecture: state management, audio pipeline (MediaRecorder, VAD, end-of-turn check, silence timers, barge-in, acknowledgement clips, fallbacks) and the MediaPipe pipeline
7. Data and storage: SQLite tables (sessions, checkpoints, quota, reports), retention and cleanup job
8. Quota accounting (neuron rates, guard thresholds), rate limiting and the fallback behaviour
9. Security and privacy controls
10. Testing strategy: unit tests (100% branch coverage on `logic/`), the candidate simulator personas and pass criteria, golden answer sets, end-to-end tests
11. Observability: what to log (and never log), latency metrics
12. Deployment: Cloudflare Pages + Hugging Face Spaces steps, env vars, `.env.example`
13. Architecture decision records (ADR-01…): why Python + LangGraph, why not Cloudflare Workers for the backend, why a code-based policy rather than an LLM, why silence is planned per turn, and why Qwen3-30B-A3B
14. Open issues

## Rules for all three documents

- **Traceability:** every page in SITEMAP lists FR IDs; every FR in the PRD names the TDD section that implements it; the TDD ends with an FR → module matrix.
- **Consistency:** the same names everywhere: routes, node names, event names, move names (WRAP, CLARIFY_BACK, SCAFFOLD, SWITCH, CHALLENGE, DEEPEN, PROBE, LATERAL, NUDGE, REPEAT), levels (`intern`, `sde1`, `sde2`) and numbers.
- Diagrams in **Mermaid** code blocks.
- Plain, specific English. Use tables for comparisons, numbered lists for steps, and no marketing language.
- Before finishing, run a **self-check** and append it to each file as a short checklist: every decision matches the sources, every FR is testable, every page and endpoint is covered, and assumptions are marked.

## Output order

Write `PRD.md` first (it defines the FR IDs), then `SITEMAP.md`, then `TECHNICAL_DESIGN.md`. If your output gets long, deliver one file per message and wait for me to say "next".
