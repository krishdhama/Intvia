# P6 report: frontend with mock data (autonomous plan "P8")

| | |
|---|---|
| Date | 2026-11-29 |
| Branch | `phase/P6-frontend-mock` (off `phase/P0-repo-tooling`; local only, not pushed) |
| Plan | `docs/AUTONOMOUS_PLAN_P3_ONWARD.md` §P8; phase mapping in `P3a-REPORT.md` (on the engine branches) |
| Result | **Done with mock data.** `npm run lint`, `typecheck`, `test` (45 passed) and `build` all green. **No new dependencies.** Visual check at 1366×768 / 1440×900 is manual (L-14) |

## ⚠ Source gap

`UI_PAGE_PROMPTS.md` (the autonomous plan's "Prompts 0–10") is **not in the repo**. The master plan says to stop and ask if it's missing. The owner said to build from `docs/ui/design-system.png`, so:
- **PNG pages 01–04** (Landing, Setup, Interview room, Report) follow the mockup's layout and style.
- **The other pages** (Consent, Device check, Preparing, Privacy, About, 404) use the same style, with content and states from `SITEMAP.md` §2.
- When `UI_PAGE_PROMPTS.md` arrives, diff it against these pages. It wins on page content, states and behaviour (D-001).

---

## 1. Results

| Check | Output |
|---|---|
| `npm run lint` (eslint + prettier) | clean |
| `npm run typecheck` (`tsc -b`, strict) | clean |
| `npm test` (vitest) | **45 passed**, 5 files |
| `npm run build` | `dist/` 188 kB JS (60 kB gzip), 20 kB CSS |
| Dependencies | unchanged from P0 (an attempted install of `react-router-dom` and fonts was declined and reverted) |

Tests:

| File | Tests | Covers |
|---|---|---|
| `styles/contrast.test.ts` | 18 | **WCAG AA (4.5:1) for every text/background token pair**; `contrast()` sanity; `tokens.ts` matches `index.css` |
| `interview/interview.test.ts` | 18 | reducer: question → listen → answer → wait; silence ladder 1 → 2 → 3; barge-in; backchannel; typing open/close/submit; mic loss opens the typed box (C8); reconnecting; closing → done; expired is final; no-op events; STT fallback needs the box. End-of-turn: unfinished words, non-final partials, pause-only path (2.5 s), backchannel at 5 s, end 5 s later. Silence timers (fake timers): rung 1 at think time, rungs 2/3 a gap after each nudge's audio, ladder ends, speech cancels, **typing focus pauses and resumes with the time left**. Timelines: VAD pauses, keystroke timeline (first keystroke = first speech) |
| `setup/setup.test.ts` | 3 | PDF/DOCX by name or type, 5 MB cap, JD 200-character minimum, no default level (FR-04) |
| `api/client.test.ts` | 4 | error envelope mapping, events retried 3× with 0.5/1/2 s backoff, no retry elsewhere, 202 → `null`, 204, non-envelope errors |
| `App.test.ts` | 2 | every SITEMAP route present; route matching with params |

---

## 2. What was built

- **Design system:** `src/index.css` Tailwind `@theme` tokens (colours from the PNG, radius 12/6 px, serif headings + sans body), `src/styles/tokens.ts`; components in `components/` (`Logo`, `TopBar`, `Countdown`, `Footer`, `Page`, `Heading`, `Stepper`, `Button`, `Card`, `Notice`, `Pill`, `ScoreBar`, `Waveform`, `RoundButton`, `Spinner`, line icons, `DevStateSwitcher`) and `setup/fields.tsx` (`ResumeDropzone`, `JdTextarea`, `LevelPicker`); **Gallery** at `/dev/gallery`.
- **Pages** (`src/pages/`), each with a dev-only state switcher (`?state=`) and mock data (`src/mock/data.ts`):

| Page | States |
|---|---|
| `/` | ready, loading, wake, quota, unsupported, error, resume link |
| `/setup` | empty, `unsupported_role`, `resume_unreadable`, rejected upload, unsupported; inline file-type, size, JD-length and level validation |
| `/consent` | ready (Continue disabled until ticked), missing setup |
| `/check` | all OK, mic denied, cam denied, no face, voice failed, **on-device speech unavailable**, speech pack downloadable/downloading, quota, IP limit (1/day), active session, upload rejected, wake |
| `/preparing/:id` | preparing, slow (> 20 s), resume-not-software warning, ready, **`unsupported_role`**, failed, not found, wake |
| `/interview/:id` | speaking, listening, answering, thinking, nudge, **typing**, mic lost, STT fallback, cam denied, TTS fallback, reconnecting, expired, **expired with partial report**, closing; Repeat / Skip / **Type instead** / End (with confirm) |
| `/report/:id` | ready (all 10 sections; confidence line as inline SVG with nudge dots; print CSS for A4), generating (202), slow (> 60 s), **partial ("Interview ended early")**, body language left out with reason, narrative unavailable, deleted (404 after 24 h), delete error |
| `/privacy`, `/about`, 404 | static; Privacy states "Speech recognition in your browser runs on your device." |

- **Logic** (`src/interview/`): `machine.ts` (reducer), `silence.ts` (`SilenceTimers`), `eot.ts` (end-of-turn), `timeline.ts`; `src/api/types.ts` (hand-written from TDD §5) and `src/api/client.ts`.
- `public/_redirects` (`/* /index.html 200`) for Pages.

## 3. Where the PNG and the docs differ (docs win, master plan §3)

| PNG | Built |
|---|---|
| "PDF only" | PDF **or DOCX** (FR-02) |
| "0 / 2,000" counter | characters still needed to reach 200 (FR-03) |
| Intern preselected | no default level (FR-04) |
| Level card copy ("Early-stage roles…") | `levels.yaml` descriptions |
| Mic / Camera / End only | plus **Repeat, Skip, Type instead**, live caption (`aria-live`), self-view, countdown (FR-30, FR-31, FR-51) |
| "Download report"; placeholder dimensions and score 82 | "Download as PDF" (FR-40); the five real dimensions from the `Report` |
| Green `#5FAE6E`, red `#D64545` as text | text uses `#2E6F3E` / `#B83232` to pass AA; bars keep the lighter green |

## 4. Assumptions (D-011)

| # | Point | Choice |
|---|---|---|
| U-1 | Router | A 40-line pathname router (`lib/router.tsx`) instead of React Router (TDD's [ASSUMPTION] dependency); no new package |
| U-2 | Fonts | System stacks headed by Source Serif 4 / Inter (used if installed); self-hosting the fonts is a later choice (needs a package or font files) |
| U-3 | API types | Hand-written from TDD §5, since `docs/openapi.json` is on `phase/P5-api`. Regenerate or diff once merged |
| U-4 | Mock-only pages | Pages render mock data and states; wiring to the client happens with real devices (P7 in the master plan) |
| U-5 | Report delete / end | Buttons navigate as the real flow would; no API call in mock mode |

## 5. Not done (needs a human with a mic, camera and browser; see L-14, L-15)

MediaRecorder, Silero VAD, on-device Web Speech (`processLocally`), MediaPipe, barge-in, audio playback and clips, keyboard shortcuts' handlers (shown, not bound), and the visual check at 1366×768 / 1440×900. The logic they need (reducer, timers, end-of-turn, timelines) is built and tested.
