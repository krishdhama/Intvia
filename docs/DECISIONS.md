# Decisions

Append-only. Never edit or delete an entry; add a new one that supersedes it.
Each entry gives the date, phase, context, decision, alternatives and source.

---

## D-001: Python 3.12, uv workspace, precedence rule

- **Date:** 2026-11-26
- **Phase:** P0
- **Context:** The machine has Python 3.14 installed. The TDD's Docker image is `python:3.12-slim` (TDD §12). The repo holds two Python parts: the engine (`intvia`) and the API.
- **Decision:**
  - Python **3.12 only**, pinned in `.python-version`. uv downloads a managed 3.12; the system 3.14 is never used.
  - One **uv workspace** (root `pyproject.toml`, `uv.lock` committed), with two members:
    - `engine/`: the installable package `intvia`;
    - `api/`: a non-package member (`[tool.uv] package = false`). TDD §2 puts `main.py` straight in `api/` and runs `uvicorn api.main:app`, so `api` is imported from the repo root (pytest `pythonpath = ["."]`) and not built as a wheel.
  - **Precedence:** TECHNICAL_DESIGN.md wins on how, PRD.md wins on what; BUILD_PROMPT.md follows both. The PNG wins on visuals; UI_PAGE_PROMPTS.md (when added) wins on page content, states and behaviour.
- **Alternatives:**
  - A `src/` layout for `api` would need a different import path than TDD §12's `api.main:app`.
  - Separate venvs per package would mean two lockfiles and two CI setups.
- **Source:** TDD §2, §12; master plan §7 (answers of 2026-11-26).

## D-002: `.env.example` carries no values; defaults live in `Settings`

- **Date:** 2026-11-26
- **Phase:** P0
- **Context:** TDD §12's `.env.example` shows values (model ids, `PORT=10000`, and so on). The P0 brief asks for the same keys **with no values**.
- **Decision:**
  - Every value in `.env.example` is empty.
  - The non-secret defaults from TDD §12 are field defaults in `intvia.config.loader.Settings`, so an empty or missing variable means "use the TDD default".
  - Secrets default to `None` and are checked only when a feature calls `require(...)`.
- **Alternatives:** Copy TDD §12 verbatim. That risks a filled-in `.env.example` drifting into a real `.env` with placeholder secrets.
- **Source:** TDD §12; P0 plan §5.

## D-003: `TEST_DATABASE_URL` added to `.env.example` (deviation from TDD §12)

- **Date:** 2026-11-26
- **Phase:** P0
- **Context:** `pg`-marked tests need a database that is never the Neon `main` branch. TDD §12 has no variable for this.
- **Decision:** `.env.example` gets `TEST_DATABASE_URL=` under the comment `# Tests (Neon dev branch; never main)`. Added for convenience. It is read only by the test suite (root `conftest.py` and `pg` tests), never by app code.
- **Alternatives:** Document it only in SETUP-ACCOUNTS and set it in the shell.
- **Source:** User answer to P0 open question 1 (2026-11-26).

## D-011: [ASSUMPTION] Frontend built from the design PNG without UI_PAGE_PROMPTS.md (P6)

- **Date:** 2026-11-29
- **Phase:** P6 (autonomous plan "P8"; built unattended, mock data)
- **Context:** `UI_PAGE_PROMPTS.md` is not in the repo. The owner said to build from `docs/ui/design-system.png` (4 page mockups). D-005 to D-010 are on the engine branches.
- **Decision:**
  - PNG pages 01–04 follow the mockup; the other pages use its style with `SITEMAP.md` content. Where the PNG and the docs differ, the docs win (`docs/plan/P6-REPORT.md` §3).
  - U-1: a 40-line router instead of React Router (no new dependency). U-2: system font stacks headed by Source Serif 4 / Inter. U-3: API types hand-written from TDD §5 until `docs/openapi.json` is merged.
  - Colour tokens `success` and `danger` are darkened from the PNG for text (AA), checked by a vitest contrast test.
- **Alternatives:** stop until `UI_PAGE_PROMPTS.md` exists (master plan risk 11); add React Router and @fontsource packages (declined by the owner this session).
- **Source:** `docs/ui/design-system.png`; SITEMAP §2–§3; TDD §6; master plan §3.
