You are updating the Intvia design documents to v1.1. A design review found one hosting blocker, several logic gaps and some improvements. Apply every change below to the documents. Do not change anything that isn't listed.

Files to edit

Find these in the repo (probably under docs/):

PRD.md
SITEMAP.md
TECHNICAL_DESIGN.md
INTVIA_BUILD_PROMPT.md / BUILD_PROMPT.md, if present. Apply the same changes so it stays consistent with the TDD.
Ground rules
Read all files fully before editing. Edit in place.
Do not renumber anything. New functional requirements are FR-50 to FR-53. New ADRs are ADR-06 and ADR-07. Existing IDs keep their numbers.
Keep the names exactly as they are: move names, node names, event names, levels (intern, sde1, sde2), routes and error codes. Add new names only where this prompt defines them.
Update every cross-reference you touch:
FR → TDD section links in the PRD
the SITEMAP coverage table
the TDD §15 FR → module matrix
the TDD §14 open issues (mark resolved ones as "Resolved in v1.1: <how>"; do not delete them)
each file's Self-check
Before writing any external fact (free-tier limits, API parameters), open the source link given and confirm it is still true. If it has changed, use the current fact and note it in the change log.
Add a change log right after each document's header table: ## Changes in v1.1, one bullet per change.
Mark any new detail that isn't specified here as [ASSUMPTION], as the docs already do.
Do not add features beyond this list.
C0. Hosting blocker: move the backend from Hugging Face Spaces to Render + Neon

Why: Hugging Face now requires a paid plan to create Docker or Gradio Spaces, and Spaces disk is not persistent. Source: https://huggingface.co/docs/hub/en/spaces-overview

New hosting:

Backend: a Render free web service (Docker). Source: https://render.com/docs/free
512 MB RAM, 0.1 CPU.
Spins down after 15 min without inbound traffic; about 1 min to wake.
Ephemeral filesystem: local files, including SQLite, are lost on restart, redeploy or spin-down.
The service listens on the PORT env var Render provides (uvicorn … --port ${PORT:-8000}).
Database: Neon free Postgres. Source: https://neon.com/faqs/managed-postgres-databases-free-tier
1 GB storage per project and 100 CU-hours/month.
Scales to zero after 5 min idle. No card needed.
Frontend: stays on Cloudflare Pages.
Models: stay on Cloudflare Workers AI.

Edits:

TDD §1 (architecture diagram and component table):
replace the "Hugging Face Space" subgraph with "Render free web service";
replace the SQLite node with "Neon Postgres (sessions · reports · quota · checkpoints · turn audio)".
TDD §2 and §5: replace "Spaces proxy" wording with "Render proxy".
The client IP still comes from the first X-Forwarded-For hop. Verify this against Render's docs.
TDD §7 Data and storage:
convert the SQL to Postgres (TIMESTAMPTZ, BYTEA, DOUBLE PRECISION, BIGSERIAL);
one database, DATABASE_URL;
LangGraph checkpointer = PostgresSaver from langgraph-checkpoint-postgres, in the same database;
remove DB_PATH, CHECKPOINT_DB_PATH, /data/… and WAL mode;
the fixed-line TTS cache moves into the container image: engine/assets/clips/, generated at build time by gen_clips.py. The server never writes it at runtime;
add the turn_audio table (see C5).
TDD §8: quota counters live in Postgres, so they survive restarts.
TDD §12 Deployment: rewrite the backend part for Render:
Dockerfile python:3.12-slim (local dev uses 3.12 as well);
Render web service from the repo, root api/, health check path /api/health;
env vars;
cold-start note.
Update .env.example: add DATABASE_URL=postgresql://…, remove the SQLite paths, and set VITE_API_BASE_URL=https://<service>.onrender.com/api.
TDD §13:
rewrite ADR-02 as "Render free web service for the backend, not Cloudflare Workers or Hugging Face Spaces". Context: the Workers CPU limit, Spaces now needing a paid plan, and ephemeral disks;
add ADR-06 "Neon Postgres instead of local SQLite": ephemeral filesystems, checkpoints, quota and reports that survive restarts, and the $0 cost.
TDD §14 issue 11 → Resolved in v1.1 (Postgres). Update the PRD §9.2 risk "free backend host sleeps or restarts" to describe Render spin-down and the about-1-minute wake. Mitigation: wake ping, Postgres state, "Waking up the server (up to a minute)" UI.
PRD: replace every Hugging Face Spaces reference (constraints, NFR-05, NFR-11, §9) with Render + Neon. SITEMAP: the landing "wake" state text becomes "Waking up the server (this can take up to a minute)".
Search all files for Hugging Face, HF, Spaces, 7860, SQLite, /data/, WAL. Replace them, except where they appear in ADR history as rejected options.
C1. Agenda extension (strong candidates must not get a shorter interview)

Why: next_topic returns WRAP when no topic is pending. A strong candidate clears a topic in about 3 turns, so a 6-topic agenda can run out around minute 20.

Edits:

TDD §3.7, next_topic:
before returning WRAP, if pending ≤ agenda.extend_when_pending_le and remaining_s − 120 ≥ agenda.extend_min_remaining_s and extensions_done < agenda.max_extensions, then request an agenda extension;
if the extension adds nothing, pick a stretch revisit: a mastered topic not yet revisited, re-entered at its level's max rung with a CHALLENGE-style question (once per topic);
WRAP only if neither is possible.
New node extend_agenda (LLM, T=0), run between choose_move and write_turn when the decision carries extend=True:
inputs: profiles, fit, level, existing topic names;
output: 2–3 new Topics from unused JD skills or resume projects, entry rung = min(2, max_rung), budgets that fit the remaining time;
validated in code: no duplicate names, anchor_key from the list or null;
failure: return nothing and fall through to the stretch revisit.
Add it to the §3.2 state diagram and node table. Add extensions_done: int to InterviewState and revisited: bool to TopicState.
policy.yaml: add
yaml
agenda:
  extend_when_pending_le: 2
  extend_min_remaining_s: 480
  max_extensions: 2
  extension_topics: 3
  stretch_revisit: true
PRD: add FR-50 "No early end for strong candidates" (Must). Given/When/Then: with at most 2 pending topics and at least 8 min of main-block time left, new topics are added. If none can be added, a mastered topic is revisited at its top rung. The interview ends before the 28:00 wrap-up only when the candidate presses End. Link it to TDD §3.7. Update FR-22's third criterion to mention extension.
TDD §8 budget: add an extension row, about 30 neurons per call (~3k input + ~500 output tokens). Verify the arithmetic with the rates in policy.yaml.
Simulator (TDD §10): the strong persona must still be interviewing at minute 27.
C2. Difficulty controller: use mean P, not a success-rate window

Why (TDD issue 7): a success rate over 4 answers can only be 0, 25, 50, 75 or 100%, never inside 55–70%.

Edits:

TDD §3.5: replace the algorithm with:
after each scored answer (incl. no-answers, P = 0):
    recent.append(P)
    since_change += 1
    if len(recent) ≥ 4 and since_change ≥ cooldown_answers:
        m = mean(recent[-4:])
        if m > 0.70: difficulty += 1; since_change = 0
        elif m < 0.55: difficulty -= 1; since_change = 0
    difficulty = clamp(difficulty, band_lo, band_hi)
initial difficulty = band middle (intern 2, sde1 3, sde2 4)
policy.yaml difficulty: becomes {window: 4, raise_above_mean_p: 0.70, lower_below_mean_p: 0.55, cooldown_answers: 2}.
Remove success_p and reset_window_on_change from this block.
Keep success_p: 0.6 under a new metrics: block. The simulator's "success rate 50–75%" check still uses it.
Replace controller_window: list[bool] in InterviewState with recent_p: list[float] and since_change: int.
PRD FR-23 and §7.5: "Given the average performance of the last 4 answers, when it is above 0.70 difficulty rises one step; below 0.55 it falls one step; at most one change every 2 answers; never outside the band."
TDD §14 issue 7 → Resolved in v1.1.
C3. CHALLENGE must be reachable (rule order)

Why (TDD issue 8): a confidently-wrong first answer on a topic makes the topic score fall below 0.40, so rule 6 (SWITCH) fires before rule 7 (CHALLENGE).

Edits:

TDD §3.6 rule 6: the topic_score < 0.40 condition applies only when the topic has at least 2 scored answers. The dont_know/off_topic/empty-after-scaffold part is unchanged. Add policy.min_scored_for_topic_switch: 2 to policy.yaml.
PRD FR-18 second criterion and the §7.3 table row 6: add "(after at least 2 scored answers on the topic)".
TDD §10 unit tests: add a test where the first answer has K = 0.2 and C = 0.8, and the expected move is CHALLENGE.
TDD §14 issue 8 → Resolved in v1.1.
C4. On-device speech recognition only (privacy, TDD issue 10)

Why: Chrome's Web Speech recognition sends audio to a server by default. The Web Speech API has SpeechRecognition.processLocally = true to force on-device recognition. It shipped in Chrome 139, and Edge has a local model. Sources:

https://developer.mozilla.org/docs/Web/API/SpeechRecognition/processLocally
https://developer.mozilla.org/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API
https://learn.microsoft.com/en-us/microsoft-edge/web-platform/speech-recognition-api

Verify the current availability and install API (for example, SpeechRecognition.available() / install()) in those docs before writing code-level details.

Edits:

TDD §6.2: Web Speech is used only with processLocally = true.
On /check, test on-device availability for en-US. Offer the language-pack install if the API supports it. [ASSUMPTION] on the exact UX.
If it's unavailable, do not use Web Speech at all:
the end-of-turn check falls back to the pause timer only (finished = 2.5 s pause);
the STT fallback becomes the typed-answer fallback (C8).
TDD §6.1 browser gate: Firefox and any browser without on-device recognition behave the same as above.
TDD §8 fallback table and §9: replace the "Third-party speech" row with "On-device only (processLocally); no browser vendor receives audio".
PRD FR-47 second criterion: the fallback is the on-device transcript if available, else the typed-answer box. Update NFR-07 to "No audio is sent to any third party except Cloudflare Workers AI for transcription."
SITEMAP /check: add the state "on-device speech unavailable → continue; end-of-turn uses pause timing only".
TDD §14 issue 10 → Resolved in v1.1. Consent text is unchanged; add one line to /privacy: "Speech recognition in your browser runs on your device."
Add ADR-07 "On-device browser speech recognition only".
C5. Keep audio bytes out of LangGraph state

Why: LangGraph checkpoints state at every step. Two MP3s per turn in TurnRecord, plus answer audio in pending_event, bloat checkpoints in a 1 GB free database.

Edits:

TurnRecord:
replace audio_mp3: bytes | None and rephrase_audio_mp3 with audio_ref: str | None and rephrase_audio_ref: str | None;
the public Turn still carries audio_mp3, filled by the engine from the store when it returns.
New Postgres table turn_audio (session_id, ref, kind [question|rephrase], mp3 BYTEA, created_at), deleted with the session at report time. Fixed lines come from the image clips, so they're never stored.
Answer audio is no longer put into the checkpoint:
FastAPI passes the bytes to the engine;
engine.send transcribes before resuming the graph and resumes with AnswerEvent(text=…, timeline=…, body_metrics=…) plus stt_meta;
the transcribe node becomes a pass-through for already-transcribed events and still handles typed text. The CLI and simulator are unaffected.
TDD §7 "What lives where" table: answer audio = request memory only.
REPEAT reads audio_ref from turn_audio, so it still makes no LLM or TTS call.
C6. Make sure follow-ups really build on the answer

Edits:

WrittenTurn gets hook: str | None.
For the same-topic moves (DEEPEN, PROBE, LATERAL, SCAFFOLD, CHALLENGE, CLARIFY_BACK), hook is required:
2–12 words;
must be a verbatim substring of the last transcript, compared after lower-casing and collapsing whitespace;
the question text must quote or clearly paraphrase it.
This is validated in code with the other write_turn checks: re-ask once, then the existing fallback.
Add hook to the TDD §3.10 write_turn output and guardrails.
PRD FR-13 acceptance: "…and the system verifies that the referenced phrase appears in the candidate's answer."
C7. De-risk latency and audio format in M0

Edits (TDD §2/§12 scripts, PRD §9.1 M0, build prompt M0):

M0 adds scripts/latency_probe.py using real Workers AI:
time Whisper on 60 s of speech, analyze_answer (~3.5k in / 350 out), write_turn (~2.5k in / 200 out) and 2 MeloTTS calls;
report p50/p95 over 10 runs and write the results to docs/DECISIONS.md.
M0 done-criteria: add "measured p50 turn latency recorded. If over 6 s, the options are written down: trim context, shorter outputs, a smaller model for write_turn, or another provider."
M0 also checks Whisper input formats. The Workers AI whisper-large-v3-turbo takes base64 audio and supports language and initial_prompt. Source: https://developers.cloudflare.com/workers-ai/models/whisper-large-v3-turbo/
Confirm whether the browser's audio/webm;codecs=opus is accepted.
If not, record Ogg/Opus if accepted, else 16 kHz mono WAV from an AudioWorklet. With WAV, raise max_answer_bytes to 6 MB (3 min × 16 kHz × 16-bit ≈ 5.8 MB) and update FR-49 and the API limits to match.
Record the result in docs/DECISIONS.md.
TDD §3.11 STT hint: pass language: "en" and initial_prompt = up to 30 JD skill names and the current topic name.
C8. "Type your answer" fallback

Why: the engine already accepts text. A typed fallback covers noisy rooms, mic problems, browsers without on-device speech, and accessibility.

Edits:

PRD: add FR-51 "Typed answer fallback" (Should).
The interview room has a "Type instead" control that is always available.
It is offered automatically when the mic is lost or STT is unavailable.
A typed answer is sent as AnswerEvent(text=…). The timeline uses the first keystroke as first_speech_ts, so F takes the typed default.
Silence timers pause while the typing box has focus and resume when it closes. [ASSUMPTION]
TDD §6.1/§6.2: add the reducer state typing and describe the timeline built from keystrokes.
SITEMAP /interview/:id: add the component TypedAnswerBox and the state "typing".
TDD §15 matrix: map FR-51.
C9. Partial report for abandoned interviews

Edits:

TDD §7 cleanup step 1: if an expired in_progress session has ≥ session.partial_report_min_scored (5) scored answers, generate the report from what was answered (status reporting → done, header marked "Interview ended early"). Otherwise expire it as before. Add partial_report_min_scored: 5 to policy.yaml under session:.
PRD: add FR-52 "Partial report" (Should). Update FR-45's second criterion: after 10 min, the candidate is offered the partial report if one exists, else a new interview.
SITEMAP: the expired notice links to /report/:id when a partial report exists.
C10. Per-IP daily limit = 1

Edits: policy.yaml quota.per_ip_daily: 1, with the comment "raise when the daily quota grows". Update PRD FR-48 (fourth → second interview) and the TDD §8 text.

C11. Start the clock at /start

Edits: started_at is set when POST /sessions/{id}/start is called (engine.begin(session_id) or equivalent), not when the greeting is generated. TDD §3.1/§3.7; §14 issue 16 → Resolved in v1.1.

C12. Non-software roles

Edits:

parse_inputs also returns domain_check: {jd_is_software_role: bool, resume_is_software: bool, reason: str}.
If the JD is not a software role, setup fails with the new error code unsupported_role: "Intvia is built for software engineering roles."
If only the resume looks non-software, it's a warning, not a failure. The candidate may be switching careers.
PRD: add FR-53 (Should). TDD §5: add unsupported_role to the status error_code list and the error table. SITEMAP /preparing/:id: a failed state with this message → back to /setup.
C13. Fix the SITEMAP flow diagram

The §1 Mermaid block is corrupted: text from the "Common states" list in §2 is spliced into it (around lines 21–23 and 51–59).

Rebuild the whole flowchart TD from the §2 route table and §3 navigation rules. Include the C4, C8, C9 and C12 states.
Restore the "Common states" list as clean bullets.
Validate that every Mermaid block in all files parses, using npx -y @mermaid-js/mermaid-cli or an equivalent parser. If you can't run it, re-read each block carefully.
Final checks (do all, then report)
Search all files: no stray Hugging Face, 7860, SQLite, /data/, success_p in the controller, controller_window or per_ip_daily: 3.
Every FR from FR-01 to FR-53 appears in the PRD, in SITEMAP §4 (where page-related) and in TDD §15.
All Mermaid blocks parse.
The TDD §8 budget total is recomputed with the extension row, and the PRD and TDD totals match.
Each file's Self-check is updated and every box is truthfully ticked.
Reply with:
a per-file list of what changed;
any fact that differed from this prompt when you checked the source links;
anything you could not apply, and why.
