Superseded by docs/PRD.md (v1.1). History only.

Intvia — Product Requirements (v1)
Nov 25, 2026 · @DHAMA JI
Overview
Intvia is a free, voice-first AI mock interviewer for software candidates. A candidate uploads a resume and pastes a job description. They pick a level: Intern, SDE-1 or SDE-2. A LangGraph agent then runs a 30-minute spoken technical interview that behaves like a real interviewer. Each question is built from the previous answer, and live knowledge and confidence scores decide whether to go deeper, probe, help or switch topic. Meanwhile the browser reads body language from the webcam. The candidate gets a scored feedback report at the end.
The whole system must run at $0: React on Cloudflare Pages, a Python FastAPI + LangGraph backend on a free host, and open models (Qwen3, Whisper, MeloTTS) on Cloudflare Workers AI's free daily allocation.
Goals and non-goals
v1 succeeds if a candidate can finish a realistic 30-minute voice interview and leave with a report that tells them what to study next.
Goals (v1)
• A spoken interview that feels like a real technical round, not a quiz.
• Questions grounded in the resume and job description and calibrated to the chosen level: challenging, never trivial or crushing.
• Real-interview behaviour: questions built from the last answer, deeper when confident, help or a topic switch when stuck, natural handling of silence.
• A final report with evidence-backed scores, strengths, gaps and a study plan.
• Body-language feedback from the webcam, processed only in the browser.
• $0 running cost at low traffic.
Non-goals (v1)
• Recruiter or company screening mode.
• Live coding and system design rounds.
• Languages other than English.
• User accounts, interview history and progress tracking.
• Model answers per question and speaking-pace or filler-word metrics.
• Proctoring or anti-cheating, and mobile apps.
Target user and decisions
The user is a job seeker practicing alone: a student or early-to-mid-career software engineer preparing for a specific role. They take the interview on a desktop Chrome or Edge browser with a mic and webcam.
Decision
Choice
Why
Audience
Candidates practicing (no recruiter mode)
Simplest scope; result goes only to the candidate
Modality
Voice + webcam video
Voice is required; video analysis can run free in the browser
Interview content
Resume deep-dive + concept questions
Built live from each answer; no live coding or system design in v1
Inputs
Resume (PDF/DOCX) + pasted job description + level (Intern, SDE-1, SDE-2)
Questions target the gap between candidate and role; level sets difficulty and depth
Feedback
One final report after the interview
No mid-interview feedback, no history
Language
English only
Best quality from the free speech models
Frontend
React on Cloudflare Pages
Free static hosting
Backend
Python FastAPI + LangGraph on a free Python host
Cloudflare's free Workers plan has a 10 ms CPU limit per request
LLM
Qwen3-30B-A3B on Cloudflare Workers AI
Open model, free daily allocation
Voice
Whisper-large-v3-turbo (STT) + MeloTTS (TTS) on Workers AI, browser speech as fallback
Clear voice matters more than volume; traffic will be low
Accounts
None; a session is deleted after its report
No storage cost, less privacy risk
User flow
A candidate goes from landing page to report in about 35 minutes, with no sign-up.
1.  Landing. One-line pitch and a Start button. The frontend pings /api/health here to wake the backend from sleep.
2.  Setup. Upload resume (PDF or DOCX, max 5 MB), paste the job description (min 200 characters), and pick a level: Intern, SDE-1 or SDE-2, each with a one-line description.
3.  Consent. Plain-language notice: video never leaves the browser; audio is sent for transcription and deleted after the report. The candidate ticks to accept.
4.  Device check. Mic level meter, camera preview with a "face detected" tick, and a test sentence played through the interviewer's voice.
5.  Preparing. The agent parses both documents and builds a topic agenda for the chosen level (target under 20 s, with a progress message).
6.  Interview room. Interviewer waveform, live caption of the current line, candidate self-view, a 30:00 countdown, and buttons: Repeat question, Skip, End interview. A Done answering button is optional; turn-taking is automatic.
7.  Answering. The mic listens as soon as the interviewer stops talking. Thinking time is allowed, silence is handled with nudges, and mid-answer pauses do not cut the candidate off (see Interview design). If the candidate starts talking over the interviewer, its audio stops.
8.  Between turns. A short acknowledgement ("Okay.", "Got it.") plays instantly while the next question is prepared, as a human would.
9.  Wrap-up and report. At about 28:00 the agent closes politely (hard stop 30:00; a running answer may finish, up to 32:00). The report appears in under 60 s, with a Download as PDF button.
10.  Cleanup. Resume and audio are deleted once the report exists. The report, with its transcript, is kept 24 h so a page refresh does not lose it, then deleted.
Interview design
The interview follows a live topic agenda, not a fixed question list. Every next question is written from the candidate's last answer. Two scores per answer, knowledge and confidence, decide the next move.
Levels
The candidate picks a level at setup. The level sets the difficulty band, how deep a topic can go, the time split and what the topics are about.
Level
Typical candidate
Difficulty band (1–5)
Max depth rung
Resume / concepts time
Focus
Intern
Student, 0 yrs
1–3
3
40% / 60%
CS fundamentals (DSA concepts, OOP, DBMS, OS, networks), academic and personal projects
SDE-1
0–2 yrs
2–4
3
50% / 50%
Fundamentals applied to their stack, debugging, testing, designing one API or schema
SDE-2
2–5 yrs
3–5
4
60% / 40%
Ownership, trade-offs, scaling, production incidents, component design inside the discussion
Depth ladder. Each topic is explored down a ladder of rungs:
1.  Recall: what it is.
2.  Mechanism: how and why it works.
3.  Trade-offs and edge cases: when it breaks or what it costs.
4.  Failure and scale: diagnosing and designing under real load (SDE-2 only).
Calibration anchors. The question-writing prompt carries examples like these for every common topic, so level actually changes the question:
Level
Example question (topic: database indexing)
Intern
"What is a database index, and why does it make lookups faster?"
SDE-1
"Your query filters on status and sorts by created_at. Which index would you add, and how would you check it's being used?"
SDE-2
"After the table grew 10×, a dashboard query went from 50 ms to 4 s. Walk me through finding the cause and fixing it without downtime."
Agenda and timing
Warm-up runs 0:00–3:00 ("walk me through your background"). The main block runs 3:00–28:00, split between resume and concept topics by level. Wrap-up runs 28:00–30:00, with a hard stop at 30:00 (a running answer may finish, up to 32:00).
The agenda holds 6–10 topics, each with a source (resume, JD or both), priority, entry rung and time budget. Priority order: skills on both resume and JD (verify the claim), then JD-only skills (one entry-level check, no grilling), then resume-only projects. The server clock is authoritative.
Signals and scores
After every answer the agent computes five signals, each from 0 to 1:
Symbol
Signal
Source
Low → high
K
Knowledge
LLM rubric: correctness, depth, coverage of the question's hidden key points
Wrong or shallow → correct, deep, complete
A
Assertiveness
LLM: hedges ("I think", "maybe", "not sure"), self-contradictions
Heavy hedging → clear commitment
F
Fluency
Browser speech timeline: pause ratio, longest pause, filler words per minute
Broken by long pauses → steady flow
L
Response latency
Time from question end to first speech against the allowed thinking time; nudges needed
Needed nudges → started promptly
S
Specificity
LLM: concrete examples, numbers, names, own decisions
Generic → concrete
Thinking out loud counts as starting to answer, so careful thinkers are not penalised. Body-language metrics go to the report only; they are too noisy to steer the interview.
C = 0.30A + 0.25F + 0.20L + 0.25S
P = 0.6K + 0.4C
C is confidence and P is answer performance. The topic score is an exponential moving average of P over the topic's turns (α = 0.5). All weights and thresholds live in policy.yaml so they can be tuned without code changes.
Next-move policy
A code node, not the LLM, picks the next move. Rules are checked in order and the first match wins:
#
Condition
Move
What the interviewer does
1
2:00 or less left
WRAP
"We're almost at time, so let's stop here."
2
Candidate asked to clarify the question
CLARIFY_BACK
Clarifies without giving the answer, then waits again
3
No answer or "I don't know", first time on this topic
SCAFFOLD
Rephrases one rung lower, or asks a narrower sub-question
4
Still stuck after a scaffold, or topic score below 0.40
SWITCH
"Let's switch gears…" and the next topic; topic marked struggling
5
K below 0.40 and C at least 0.70 (confidently wrong)
CHALLENGE
Polite pushback: "What happens if two requests hit that at once?"
6
P at least 0.75 and depth below the level's max
DEEPEN
Next rung on the same thread, built on their words
7
P at least 0.75 at max depth
SWITCH (mastered)
SDE-2 first gets one CHALLENGE at the ceiling
8
S below 0.40
PROBE
"Can you walk me through a specific time you did that?"
9
Anything else (P from 0.40 to 0.75)
LATERAL
Another question at the same depth on this topic; max 2, then SWITCH
A topic also ends after 5 turns or when its time budget runs out.
Difficulty control
The interview aims to stay hard but not crushing: the candidate should succeed (P ≥ 0.6) on about 55–70% of answers. Over the last 4 answers, a success rate above 70% raises difficulty one step and below 55% lowers it one step. Difficulty never leaves the level's band and starts in its middle.
Silence and turn-taking
Silence is handled like a human interviewer would, inside the graph. Each question is written together with its nudge lines and rephrase. The browser plays them at the right moment, and every silence event goes back into the graph, which records it and uses it for L and F.
Situation
Default timing
What happens
Silent after a question
Thinking time = 6 s + 2 s × difficulty, max 16 s
Nudge 1: "Take your time; thinking out loud is fine."
Still silent
+12 s
Nudge 2: the rephrased, narrower version of the question
Still silent
+12 s
"No problem, let's look at something else." Counts as no answer; next move SWITCH
Pause mid-answer, sentence unfinished
1.5 s
End-of-turn check; keeps listening
Long pause mid-answer, thought unfinished
5 s
Backchannel: "Mm-hm, go on."
Pause after a finished thought
2.5 s
Answer ends; an acknowledgement plays at once while the next turn is prepared
Answer runs very long
3 min
"Let me stop you there…" and the next move
Candidate talks over the interviewer
Immediately
Interviewer audio stops; the mic listens
The end-of-turn check uses the browser's live partial transcript (Web Speech recognition) to spot unfinished sentences, such as ones ending in "and", "so" or "because". Workers AI's turn-detection model (smart-turn-v2) is an optional upgrade.
Question writing and persona
• Built on the candidate's own words: "You said you sharded by user ID — what happened to cross-user queries?"
• One question, at most 2 sentences and 40 words, natural spoken English.
• Written for the current difficulty and rung; never repeats a concept already asked.
• Each question carries a rephrase, 3–5 hidden key points used for scoring, its difficulty and rung.
• Topic switches use a short bridge line.
• Professional, warm, concise. No hints, answers, scores or praise during the interview; acknowledgements are neutral and varied.
• Stays in role if the candidate asks for answers or a score or tries to change its instructions. Resume, JD and transcripts are untrusted data.
Final report
The report gives an overall score out of 100, judged against the chosen level. It is computed in code from per-answer ratings, never invented by the LLM in one shot, and every rating cites the candidate's own words.
Scoring. Each answer is rated 1–5 per dimension with a justification and a short quote. Rubric anchors are written per level: an answer that earns 4 on depth for an Intern may earn 2 for an SDE-2. Harder questions count more: an answer's weight is its difficulty divided by the middle of the level's band. Readiness label: 80+ Ready, 60–79 Almost there, under 60 Needs practice.
Dimension
Weight
What it measures
Technical correctness
30%
Are the facts and reasoning right?
Depth
25%
Goes beyond definitions to trade-offs, internals, edge cases
Problem-solving
15%
Structures an approach, reasons out loud when unsure
Communication and confidence
15%
Clear, structured, committed answers (uses C)
Ownership of resume claims
15%
Explains own work in specific, consistent detail (resume topics only; otherwise weights renormalised)
Report sections
1.  Header: role from the JD, level, date, duration, overall score and readiness label.
2.  Dimension scores with a 2–3 sentence justification each.
3.  Topic map: for each topic, the deepest rung reached, knowledge, confidence and outcome (mastered, solid, struggling, not reached).
4.  Confidence over the interview: a line of C per answer, with silence nudges marked.
5.  JD skill coverage: each required skill marked demonstrated, partly or not shown.
6.  Per-question summary: question, the move that led to it (deepen, probe, scaffold…), 1-line answer summary, rating, missing key points.
7.  Top 3 strengths and top 3 improvement areas, each with a quote from the transcript.
8.  Study plan: 5–8 topics in priority order, each with what to practise, pitched at the chosen level.
9.  Body language (if the camera was on): metrics and 2–3 tips, labelled as heuristic.
10.  Appendix: full transcript with timestamps and silence events.
Body-language analysis
The webcam analysis runs entirely in the browser with MediaPipe (@mediapipe/tasks-vision, WASM), so it costs nothing and no video frame is ever uploaded. Only numeric summaries go to the backend, one per answer.
How. Run the Face Landmarker (with blendshapes) and the Pose Landmarker at 3–5 frames per second while the candidate is answering. Aggregate per answer, then over the whole interview.
Metric
Derived from
Shown in report as
Face in frame
Face detected / frames sampled
% of answering time
Eye contact (proxy)
Head yaw and pitch within about ±15° of the camera, plus iris position
% of answering time
Looking-away events
Gaze outside the range for more than 2 s
Count per answer
Head movement
Frame-to-frame nose landmark displacement
Low / moderate / high
Posture
Shoulder tilt and face size change (leaning in or away)
Stable / some shifting / frequent shifting
Expression
Smile and brow blendshapes
Share of time neutral, positive, tense
Rules.
• If camera access is denied or no face is detected for most of the interview, the report omits this section and says why.
• Feedback is phrased as tips, never as judgments of personality or honesty.
• The report states that the metrics are approximate and depend on lighting and camera position.
• If the device is slow, frame rate drops automatically so voice capture is never affected.
Architecture
Three parts, all on free tiers: a static React app, one Python service that owns the interview, and Cloudflare Workers AI for every model call.
The backend is the product; hosting is incidental. All interview logic, including speech-to-text and text-to-speech calls, runs inside the LangGraph graph, and FastAPI is a thin wrapper. Only audio, text and numbers cross from the browser; the webcam feed never does.
Layer
Technology
Hosting (free)
Frontend
React 18 + Vite + TypeScript, Tailwind CSS
Cloudflare Pages
Audio capture
MediaRecorder (webm/opus) + Silero VAD (@ricky0123/vad-web)
In browser
Body language
@mediapipe/tasks-vision Face + Pose Landmarker
In browser
API
Python 3.11, FastAPI, Pydantic v2, Uvicorn
Hugging Face Spaces (Docker)
Agent
LangGraph with a SQLite checkpointer
Same container
Document parsing
PyMuPDF (PDF), python-docx (DOCX)
Same container
LLM
@cf/qwen/qwen3-30b-a3b-fp8 via Workers AI REST API
Cloudflare Workers AI
Speech-to-text
@cf/openai/whisper-large-v3-turbo
Cloudflare Workers AI
Text-to-speech
@cf/myshell-ai/melotts (English)
Cloudflare Workers AI
Fallback voice
Browser SpeechSynthesis and Web Speech recognition
In browser
One interview turn
1.  The interviewer's line plays and its caption shows. The browser starts the silence timers from the turn's silence plan.
2.  The mic listens. If a silence threshold passes, the browser sends a silence event and the graph replies with the planned nudge.
3.  When the end-of-turn check says the answer is over, the browser plays an instant acknowledgement and sends an answer event: audio, speech timeline and body metrics.
4.  The graph transcribes the audio with Whisper, analyses the answer with the LLM, computes K, C and P in code, and picks the next move.
5.  The graph writes the next line from the answer with the LLM and voices it with MeloTTS. The API returns text, audio and the next silence plan.
Agent design (LangGraph)
The backend is a standalone interview engine: one LangGraph graph that takes events in (answer, silence, control) and returns the interviewer's next turn. The web app, a CLI, an automated candidate simulator and a future Claude Code skill all drive it through the same interface.
Every event, including silence and button presses, reaches one policy node: Choose next move. During the interview only Analyze answer and Write next turn call the LLM. Scoring and decisions are plain code, so they are fast, testable and tunable.
Engine interface
engine = InterviewEngine(config)            # policy.yaml, level profiles, providers
turn = engine.start(resume, jd, level)      # -> Turn (greeting)
turn = engine.send(session_id, event)       # AnswerEvent | SilenceEvent | ControlEvent -> Turn
report = engine.report(session_id)
Event
Sent when
Payload
answer
The end-of-turn check says the answer is over
Audio or text, speech timeline (onset latency, pauses), body metrics
silence
A threshold in the turn's silence plan passes
Phase (pre-answer or mid-answer), seconds, nudge rung
control
Repeat, Skip or End is pressed
Action
Every Turn returned carries: text, audio, kind (greeting, question, follow-up, nudge, backchannel, bridge, closing), the silence plan (thinking time, nudge lines and timings, rephrase) and remaining time.
Nodes
Node
What it does
LLM call
parse_inputs
Extracts text; turns resume and JD into CandidateProfile and JobProfile
Yes
analyze_fit
Marks each JD skill strong, claimed or missing against the chosen level
Yes
build_agenda
6–10 topics with source, priority, entry rung and time budget, using the level profile
Yes
open_interview
Greeting and warm-up question
No (template)
speak
Voices the turn with MeloTTS (repeated lines cached) and emits it with its silence plan
No
listen
interrupt(); resumes with the next event
No
route_event
Answer → transcribe; silence or control → choose_move
No
transcribe
Whisper, merged with the browser's speech timeline
No
analyze_answer
Intent (answer, clarification request, don't know, off-topic), rubric ratings, key points covered, A and S, new claims, gaps
Yes
score_signals
Computes K, F, L, C, P, the topic average and the difficulty controller
No
choose_move
Applies the next-move policy, silence ladder and clock; picks the move and topic
No
write_turn
Writes the next line for that move, built on the answer, plus rephrase, hidden key points and nudge lines
Yes
close_interview
Closing line
No (template)
generate_report
Computes scores in code; the LLM writes the narrative from stored evidence only
Yes
State (sketch)
class InterviewState(TypedDict):
    session_id: str
    level: Literal["intern", "sde1", "sde2"]
    candidate: CandidateProfile
    job: JobProfile
    fit: FitAnalysis
    agenda: list[Topic]                    # name, source, priority, entry_rung, budget_s
    topic_states: dict[str, TopicState]    # rung, turns, score_ema, scaffolds, laterals, status
    current_topic: str | None
    difficulty: int                        # controller output, clamped to the level band
    last_turn: Turn                        # text, kind, key_points, rephrase, silence_plan
    pending_event: Event | None
    history: list[Exchange]                # turn, transcript, K/A/F/L/S/C/P, move, timings
    running_summary: str                   # compressed older exchanges
    asked_concepts: list[str]              # never ask the same concept twice
    started_at: datetime
    next_move: Move | None
    report: Report | None
LLM rules
• Two LLM calls per answered turn (analyse, write). Silence and control events usually need none, because nudge lines are written with the question.
• Every LLM output is a Pydantic model; invalid output is re-asked once with the validation error, then a safe default is used.
• Temperature 0.4 for writing turns, 0 for analysis and scoring. Qwen3 thinking mode is off.
• Per-call context stays near 3k tokens: system prompt, level profile and calibration anchors, profile summaries, current topic state, the last 4 exchanges and the running summary.
• Prompts live in versioned files (prompts/*.md), not inline strings.
Candidate simulator. An LLM plays candidate personas through the same engine: strong, average, silent, rambling, nervous, and confidently wrong. Tests check that a silent candidate gets nudged and moved on, a strong one reaches rung 3 or deeper, the success rate settles at 50–75%, and no concept is asked twice.
API contract
The HTTP API is a thin wrapper over the engine interface: one endpoint receives every event. REST with JSON, plus multipart for audio and uploads, works on free hosts that do not keep WebSockets alive. All routes are under /api and identify the session by an unguessable UUID.
Method
Path
Request
Response
GET
/health
—
{status, quota_remaining}; also wakes a sleeping host
POST
/sessions
multipart: resume file, job_description text, level (intern, sde1, sde2)
{session_id, status: "preparing"}
GET
/sessions/{id}
—
{status: preparing | ready | in_progress | reporting | done | failed, remaining_s}
POST
/sessions/{id}/start
—
First Turn (greeting)
POST
/sessions/{id}/events
multipart: type (answer, silence, control), plus audio or transcript, speech_timeline, body_metrics for answers; phase, seconds, rung for silence; action for control
{transcript?, turn: Turn, remaining_s, done, stt_fallback}
GET
/sessions/{id}/report
—
Report JSON, or 202 while generating
DELETE
/sessions/{id}
—
204; deletes everything for the session
Conventions. Errors return {error: {code, message}} with a proper HTTP status. A Turn's audio is MP3 from MeloTTS; when it is null, the frontend speaks the text with the browser's speech synthesis. Answer audio is capped at 3 minutes and 5 MB. A session can be resumed for 10 minutes after a disconnect.
Free-tier budget
The adaptive design costs about 2,300 of the 10,000 free Workers AI neurons per interview, so the free tier covers about 4 full interviews a day. That fits the expected low traffic; the budget resets at 00:00 UTC (Workers AI pricing).
Item
Assumption per interview
Rate (neurons)
Neurons
LLM: answer analysis (Qwen3-30B-A3B)
~22 answers, ~3.5k input + ~350 output tokens each
4,625 per M input, 30,475 per M output
~590
LLM: next-turn writing
~24 turns, ~2.5k input + ~200 output tokens each
same
~420
LLM: setup + report
~25k input + ~6k output tokens
same
~300
Speech-to-text (Whisper-large-v3-turbo)
~18 min of candidate audio
46.63 per audio min
~840
Text-to-speech (MeloTTS)
~7 min of interviewer audio, incl. nudges
18.63 per audio min
~130
Total


~2,280
These are estimates to check against real usage in M3. Speech-to-text is the largest single cost. Common lines (acknowledgements, nudges, bridges) are voiced once and cached.
Quota guard.
• The backend counts neurons used per UTC day (from token counts and audio length) in a small SQLite table.
• A new interview starts only if at least 2,500 neurons remain; otherwise the landing page shows "Today's free interviews are used up, try again after 05:30 IST".
• If a call fails with a quota error mid-interview, TTS falls back to browser speech synthesis and STT to the browser's Web Speech recognition, so the interview can finish.
• Limit: one active interview per IP address and 3 interviews per IP per day.
Privacy, security and quality bar
Intvia keeps nothing beyond 24 hours and never uploads video.
Privacy
• Video stays in the browser; only per-answer numeric metrics are sent.
• Resume text and audio are deleted when the report is generated; the report and transcript after 24 h; DELETE /sessions/{id} removes everything at once.
• Logs carry session IDs and timings only, never resume text, transcripts or audio.
Security
• CORS allows only the Cloudflare Pages domain (and localhost in development).
• Uploads are checked by type and size; files are parsed in memory, never executed.
• Resume, JD and transcripts are passed to the LLM as clearly delimited data, and the system prompt tells the model to ignore instructions inside them (prompt-injection defence).
• The Cloudflare API token lives only in the backend host's secrets, scoped to Workers AI.
• Rate limits per IP as in the quota guard.
Performance and reliability
Requirement
Target
Turn latency (answer uploaded → next question starts playing)
p50 ≤ 6 s, p95 ≤ 10 s; an acknowledgement plays within 300 ms
Interview preparation
≤ 20 s
Report generation
≤ 60 s
Backend cold start
Covered by the landing-page wake-up ping; UI shows "Waking up the server"
LLM call failure
Retry twice with backoff; on invalid JSON, re-ask once with the validation error
Browser disconnect
Session can be resumed for 10 minutes from the same browser
Browsers
Chrome and Edge desktop supported; Firefox best effort; mobile not supported in v1
Accessibility
Captions of every interviewer line always visible; full keyboard control
Milestones
Build in seven milestones, each ending in something runnable. The backend comes first: the interview engine and its simulator are built and tuned in text before any UI, voice or hosting work.
1.  M0 — Skeleton and providers. Monorepo, config, provider interfaces for LLM, speech-to-text and text-to-speech, Workers AI clients.
    ◦ Done when: smoke scripts get replies from Qwen3, Whisper and MeloTTS.
2.  M1 — Interview engine, text only. Every graph node, level profiles, policy.yaml, signals, silence ladder, report. Driven from a CLI where typed answers carry timings and a /silence command sends silence events.
    ◦ Done when: a full CLI interview at each level produces a valid report; unit tests cover every policy row, the difficulty controller, the silence ladder and scoring.
3.  M2 — Candidate simulator and tuning. LLM personas (strong, average, silent, rambling, nervous, confidently wrong), golden answers per level, an evaluation run that reports per-persona metrics.
    ◦ Done when: silent personas are nudged then moved on, strong ones reach rung 3+, success rate settles at 50–75%, no concept repeats, and a judge rates questions as level-appropriate.
4.  M3 — API and voice web app. FastAPI wrapper, React flow with level picker, recorder, silence timers, end-of-turn check, barge-in, acknowledgement clips, Whisper and MeloTTS, neuron counting.
    ◦ Done when: a 30-minute spoken interview completes with p50 turn latency ≤ 6 s; real neuron usage is recorded.
5.  M4 — Body language. MediaPipe metrics in the browser, sent with each answer.
    ◦ Done when: metrics appear in the report and the camera-denied path works.
6.  M5 — Report page. Report UI, topic map, confidence line and Download as PDF.
    ◦ Done when: the PDF prints cleanly on A4 with all sections.
7.  M6 — Hardening and deploy. Quota guard, rate limits, error states, cleanup job, disconnect resume, deploy to Cloudflare Pages and Hugging Face Spaces.
    ◦ Done when: every failure path in this doc shows a clear message, and 3 test users finish an interview unaided.
Risks, open questions and future scope
The biggest risk is free-tier dependency: Cloudflare moved some Workers AI models to the paid plan in July 2026 (changelog). Every model sits behind a provider interface so it can be swapped by changing one environment variable.
Risk
Impact
Mitigation
Qwen3 or Whisper leaves the free plan
Interviews stop
Provider interface; fallbacks: another free Workers AI model, Groq or Gemini free tiers, or Ollama locally
Qwen3-30B-A3B judges answers inconsistently
Unfair scores
Strict rubric with anchored examples, structured JSON output, scores computed in code, golden test set of rated answers
Free backend host sleeps or restarts
Slow first load, lost sessions
Wake-up ping, SQLite checkpoints on disk, clear "waking up" UI
10,000 neurons a day run out
Only ~4 interviews a day
Quota guard, browser speech fallback, paid plan only if traffic grows
Two LLM calls per turn push latency past 6 s
Poor experience
Instant acknowledgement clip, short outputs, thinking mode off, a "thinking…" cue in the UI
Whisper mishears technical terms or accents
Wrong evaluation
Pass JD skill names as a prompt hint where supported; evaluator told to tolerate transcription errors
Open questions
• Which free Python host: Hugging Face Spaces (Docker, more memory, sleeps when idle) or Render (512 MB, sleeps after 15 min)? Default: Hugging Face Spaces.
• Interviewer visual: animated waveform (default) or a simple 2D avatar?
• Product name and domain for Cloudflare Pages.
Future scope (after v1)
• Interview history and progress tracking (needs accounts).
• Model answers per question; speaking pace and filler-word metrics.
• Live coding round with a sandboxed runner; system design round with a whiteboard.
• Recruiter screening mode.
• Hinglish and other languages
