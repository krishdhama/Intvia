# Intvia: Sitemap and Information Architecture (v1.1)

| | |
|---|---|
| Version | 1.1 |
| Date | 2026-11-25 |
| Depends on | `PRD.md` (FR IDs), `TECHNICAL_DESIGN.md` (API, frontend architecture) |
| Platform | Desktop Chrome and Edge (Firefox best effort, mobile unsupported) |

## Changes in v1.1

- C13: rebuilt the §1 flow diagram from the route table and navigation rules (the v1 Mermaid block was corrupted) and restored the "Common states" list.
- C0: the landing "wake" state text is now "Waking up the server (this can take up to a minute)". The backend now runs on Render's free tier, which takes about 1 minute to wake.
- C4: `/check` gets the state "on-device speech unavailable → continue; end-of-turn uses pause timing only". `/privacy` gets the line "Speech recognition in your browser runs on your device." The STT fallback in `/interview/:id` is now the on-device transcript or the typed box.
- C8: `/interview/:id` gets the `TypedAnswerBox` component and the `typing` state (FR-51).
- C9: the expired notice links to `/report/:id` when a partial report exists (FR-52).
- C10: the per-IP limit message on `/check` now refers to 1 interview per day.
- C12: `/preparing/:id` gets the `unsupported_role` failed state, which leads back to `/setup` (FR-53).
- C1: FR-50 added to the coverage table (`/interview/:id`).

---

## 1. Flow diagram

```mermaid
flowchart TD
    L["/ Landing"] -->|Start| S["/setup"]
    L -->|link| AB["/about"]
    L -->|link| PR["/privacy"]
    L -->|"Resume your interview (within 10 min)"| I
    L -. "quota used up: Start disabled" .-> L
    L -. "mobile or unsupported browser" .-> UB["Unsupported-browser notice (on /)"]

    S -->|"valid resume, JD, level"| C["/consent"]
    S -. "invalid file or JD too short" .-> S

    C -->|"ticked + Continue"| D["/check"]
    C -->|Back| S
    C -->|link| PR

    D -->|"mic OK → POST /sessions"| P["/preparing/:id"]
    D -. "mic denied: blocked" .-> D
    D -. "camera denied: may continue" .-> P
    D -. "on-device speech unavailable: continue, pause timing only" .-> P
    D -. "429 quota or IP limit" .-> L
    D -. "409 active session" .-> D
    D -. "413 or 415 upload rejected" .-> S

    P -->|"status ready → POST /start"| I["/interview/:id"]
    P -. "failed, incl. unsupported_role" .-> S

    I -. "Type instead, mic lost or STT unavailable" .-> T["Typing state (on /interview/:id)"]
    T -->|"typed answer sent or box closed"| I
    I -->|"WRAP, End or time up"| R["/report/:id"]
    I -. "disconnect within 10 min, same browser" .-> I
    I -. "disconnect over 10 min" .-> X["Expired notice (on /interview/:id)"]
    X -->|"partial report exists"| R
    X -->|"no partial report"| L

    R -. "202 generating" .-> R
    R -->|"Delete my data now"| L
    R -. "404 after 24 h" .-> G["Deleted notice (on /report/:id)"]
    G --> L

    N["404 Not found"] --> L
    AB --> S
    PR --> L
```

---

## 2. Route table

Every route is client-side, served by one Vite SPA on Cloudflare Pages. All API paths are under `/api` (TDD §5).

Common states, used in the "States" column:

- **wake**: backend waking up: "Waking up the server (this can take up to a minute)"
- **quota**: today's free interviews are used up
- **unsupported**: mobile or unsupported browser
- **mic-denied** and **cam-denied**: permission was refused
- **loading**, **error** and **empty** have their usual meanings.

| Route | Page | Purpose | Entry points | Exits | Main components | Data (API) | States to handle | FR IDs |
|---|---|---|---|---|---|---|---|---|
| `/` | Landing | Pitch, wake the backend, gate on quota | Direct visit, links from every page, the expired and deleted notices | `/setup`, `/about`, `/privacy`, `/interview/:id` (resume link) | Hero with a one-line pitch, Start button, quota banner, unsupported-browser banner, resume link, footer links | `GET /health` on mount | loading, wake, quota (Start disabled, "try again after 05:30 IST"), unsupported (Start disabled), error (health failed after retries: "Server unavailable, try again later") | FR-01, FR-45, FR-46, NFR-05, NFR-10 |
| `/setup` | Setup | Collect resume, JD and level | `/` Start, `/consent` Back, `/check` (413/415), `/preparing/:id` on failure, `/about` CTA | `/consent` | ResumeDropzone, JdTextarea with a character counter, LevelPicker (3 cards with one-line descriptions), Continue | None (validated client-side; the server re-validates in `POST /sessions`) | empty, invalid file type, file > 5 MB, JD < 200 chars, no level chosen, unsupported, returned with a failure reason (including `unsupported_role`) | FR-02, FR-03, FR-04, FR-08, FR-53 |
| `/consent` | Consent | Informed consent before any data leaves the browser | `/setup` | `/check`, `/setup` (Back), `/privacy` | Plain-language notice, consent checkbox, Continue | None | not ticked (Continue disabled), direct visit without setup data → redirect to `/setup` | FR-05, FR-41, FR-42, FR-43 |
| `/check` | Device check | Confirm mic, camera, voice and on-device speech before starting | `/consent` | `/preparing/:id` (after `POST /sessions`), `/` (on 429 quota), `/setup` (413/415) | MicLevelMeter, CameraPreview with a "face detected" tick, Play test button, on-device speech check (with language-pack install when offered), Start interview | `POST /sessions` (multipart: resume, job_description, level) on Start | mic-denied (blocked, with help text), cam-denied (allowed, warns the body-language section will be left out), no face (warning only), test voice failed (falls back to browser speech), **on-device speech unavailable → continue; end-of-turn uses pause timing only** (typed answers stay available), language pack downloading, 429 quota → `/` with quota banner, 429 IP limit ("1 interview per day from this network"), 409 active session (message), 413 or 415 upload rejected → back to `/setup`, wake, direct visit without setup data → `/setup` | FR-02, FR-06, FR-35, FR-46, FR-47, FR-48 |
| `/preparing/:id` | Preparing | Wait while documents are parsed and the agenda is built | `/check` | `/interview/:id`, `/setup` (failure) | Progress message, spinner, elapsed time, resume-domain warning **[ASSUMPTION: shown here]** | Poll `GET /sessions/{id}` every 1 s **[ASSUMPTION: 1 s]** until `ready`, then `POST /sessions/{id}/start` | loading, preparing > 20 s ("Taking longer than usual…"), `failed` (reason + back to `/setup`), **`failed` with `unsupported_role` ("Intvia is built for software engineering roles.") → back to `/setup`**, resume-not-software warning (continue), 404 (unknown or deleted id → `/`), status already `in_progress` → `/interview/:id`, wake | FR-07, FR-11, FR-53, NFR-04 |
| `/interview/:id` | Interview room | Run the 30-minute spoken interview | `/preparing/:id`, reload or return within 10 min, `/` resume link | `/report/:id`, `/` (expired, no partial report) | InterviewerWaveform, LiveCaption, SelfView, Countdown (from `remaining_s`), Repeat / Skip / End buttons, optional Done answering, **TypedAnswerBox ("Type instead")**, ThinkingCue, ConnectionBanner | `POST /sessions/{id}/events` (answer, silence, control); `GET /sessions/{id}` on reload; control `repeat` to fetch the current turn after reload **[ASSUMPTION]** | loading, thinking (> 1 s wait), **typing** (silence timers paused while the box has focus), mic-denied or mic lost mid-interview (TypedAnswerBox offered), cam-denied (continues without body metrics), TTS fallback (null audio → browser speech), STT fallback (`stt_fallback: true` → on-device transcript if available, else TypedAnswerBox), network error (retry with banner), reconnect within 10 min (resume), expired over 10 min (notice; links to `/report/:id` if a partial report exists, else `/`), status `reporting`/`done` → `/report/:id`, status `preparing` → `/preparing/:id`, 404 → `/` | FR-12–FR-34, FR-45, FR-47, FR-49, FR-50, FR-51, FR-52, NFR-01–NFR-03, NFR-09, NFR-12 |
| `/report/:id` | Report | Show and download the report; delete data | `/interview/:id`, the expired notice (partial report), reload within 24 h | `/` (new interview or after delete), print dialog | ReportHeader (shows "Interview ended early" when applicable), DimensionScores, TopicMap, ConfidenceChart, SkillCoverage, QuestionList, StrengthsImprovements, StudyPlan, BodyLanguage (optional), TranscriptAppendix, Download as PDF, Delete my data now | `GET /sessions/{id}/report` (poll while 202); `DELETE /sessions/{id}` | loading, generating (202, poll every 2 s **[ASSUMPTION]**), > 60 s ("Still writing your report…"), partial report (ended early), body-language section left out (shows the reason), 404 → "This report was deleted after 24 hours" notice, delete confirm, delete error | FR-35–FR-40, FR-43, FR-44, FR-52, NFR-04 |
| `/privacy` | Privacy | Full data-handling explanation | Footer, `/consent` link, `/` | `/` | Static content: what is collected, where it goes, deletion times, no video upload, no accounts, **"Speech recognition in your browser runs on your device."** | None | none (static) | FR-41, FR-42, FR-43, FR-44, NFR-07 |
| `/about` | How it works **[ASSUMPTION: content not specified by sources]** | Explain levels, the depth ladder, silence handling and the report, so candidates know what to expect | Footer, `/` | `/setup`, `/` | Static content: level table, depth ladder, "thinking out loud is fine", sample report outline | None | none (static) | FR-08, FR-09, FR-25, FR-38 |
| `*` | 404 Not found **[ASSUMPTION: content not specified by sources]** | Unknown route | Any bad URL | `/` | Message + link home | None | none | — |

No pages beyond the handoff's minimum set are added.

---

## 3. Navigation rules

| Situation | Behaviour |
|---|---|
| **Refresh on `/setup`, `/consent` or `/check`** | The resume file is held only in memory, so it is lost. The JD text and level are kept in `sessionStorage` and restored on `/setup` **[ASSUMPTION]**. `/consent` and `/check` without setup data redirect to `/setup`. |
| **Refresh on `/preparing/:id`** | Polling resumes from `GET /sessions/{id}`. |
| **Refresh on `/interview/:id`** | The page calls `GET /sessions/{id}`. If the status is `in_progress`, it sends a `control: repeat` event to get the current turn again and continues. The server clock keeps running, so remaining time is shown from `remaining_s`. |
| **Back button during the interview** | A `beforeunload` prompt and a history guard ask "Leave the interview?" **[ASSUMPTION]**. If the candidate leaves, the session stays resumable for 10 min. |
| **Tab closed or network lost mid-interview** | The session can be resumed for **10 minutes** from the same browser. The session id is kept in `localStorage` **[ASSUMPTION]**, and the landing page offers "Resume your interview" while it is valid. After 10 min with no event, the session expires. If it had at least 5 scored answers, a partial report is generated and the expired notice links to `/report/:id`. Otherwise all its data is deleted at the next cleanup. |
| **End interview button** | Confirm dialog → `control: end` → closing line → `/report/:id`. |
| **Time up** | The interviewer wraps up from 28:00. The hard stop is 30:00, and a running answer may finish by 32:00. Then → `/report/:id`. |
| **Report after 24 h** | `GET /sessions/{id}/report` returns 404. The page shows "This report was deleted after 24 hours" with a link to start again. |
| **After "Delete my data now"** | `DELETE /sessions/{id}` → 204 → `/`. Revisiting the report URL gives the deleted notice. |
| **Visiting `/interview/:id` or `/report/:id` for a session in another state** | Redirect by status: `preparing` → `/preparing/:id`, `ready`/`in_progress` → `/interview/:id`, `reporting`/`done` → `/report/:id`, `failed` → `/setup` with the reason. |
| **Unsupported browser or mobile** | Detected on `/`. Start and Setup are disabled with an explanation. Static pages still work. |
| **No on-device speech recognition** (e.g. Firefox, or a browser without the local language pack) | The interview runs as normal. The end-of-turn check uses pause timing only, and the typed-answer box is the STT fallback. |

---

## 4. Requirement coverage (FR → page)

| FR | Page(s) |
|---|---|
| FR-01 | `/` |
| FR-02, FR-03, FR-04 | `/setup` (FR-02 also re-checked by `/check` on submit) |
| FR-05 | `/consent` |
| FR-06 | `/check` |
| FR-07 | `/preparing/:id` |
| FR-08 | `/setup`, `/about`, `/interview/:id` (behaviour) |
| FR-09–FR-34 | `/interview/:id` (FR-09 and FR-25 also explained on `/about`; FR-11 runs during `/preparing/:id`) |
| FR-35 | `/check` (warning), `/report/:id` |
| FR-36–FR-40 | `/report/:id` |
| FR-41–FR-44 | `/consent`, `/privacy`, `/report/:id` (FR-44) |
| FR-45 | `/interview/:id`, `/` (resume link) |
| FR-46 | `/`, `/check` |
| FR-47 | `/interview/:id`, `/check` (on-device check) |
| FR-48 | `/check` |
| FR-49 | `/interview/:id` |
| FR-50 | `/interview/:id` (behaviour) |
| FR-51 | `/interview/:id` (TypedAnswerBox, typing state) |
| FR-52 | `/interview/:id` (expired notice), `/report/:id` |
| FR-53 | `/preparing/:id`, `/setup` |

Every FR from FR-01 to FR-53 maps to at least one page.

---

## 5. Open issues

1. Neither source says *when* `POST /sessions` is sent. This sitemap sends it when the candidate presses Start on `/check`, so a session (and its per-IP active slot) exists only once the devices are confirmed **[ASSUMPTION]**.
2. The sources have no "get current turn" endpoint. Resuming after a reload re-uses the `repeat` control event, which re-emits the last turn without an LLM call **[ASSUMPTION]**.

---

## Self-check

- [x] Every route from the handoff is covered: `/`, `/setup`, `/consent`, `/check`, `/preparing/:id`, `/interview/:id`, `/report/:id`, `/privacy`, `/about`, 404. No extra pages.
- [x] Every page lists its API calls, the states it must handle (loading, error, empty, quota, unsupported browser, camera denied, mic denied, waking up, on-device speech unavailable, typing, unsupported role, partial report) and its FR IDs.
- [x] Every FR (FR-01…FR-53) appears on at least one page (§4).
- [x] Navigation rules cover refresh, the back button, closing the tab (10-min resume and partial report) and the 24-h deletion.
- [x] The §1 Mermaid diagram was rebuilt from §2 and §3 and checked with a parser (see the v1.1 change report).
- [x] Route, endpoint, status and error-code names match TECHNICAL_DESIGN.md. Assumptions are marked **[ASSUMPTION]**.
