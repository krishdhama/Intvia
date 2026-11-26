# P0: Repo and tooling

| | |
|---|---|
| Status | Plan for review |
| Date | 2026-11-26 |
| Branch | `phase/P0-repo-tooling` off `main` (`32ac51c`) |
| Goal | A monorepo that lints, type-checks, tests and runs CI from the first commit |
| Delivers | NFR-14 (tooling half), NFR-08 (secrets handling), NFR-13 (env-var layout) |
| Out of scope | Providers, logic, graph, API routes, real UI. Only empty packages with one smoke test each |

---

## 1. Files created

Layout follows TDD §2. Only the folders P0 needs are created; the rest appear in the phase that fills them.

```
.editorconfig
.gitattributes
.gitignore
.pre-commit-config.yaml
.python-version                 3.12
.env.example                    keys exactly as TDD §12, no values (§5)
pyproject.toml                  uv workspace root + all tool config
uv.lock                         committed
conftest.py                     pg-marker skip (§4)
README.md                       rewritten in UTF-8
.github/workflows/ci.yml
engine/
  pyproject.toml                package `intvia` (hatchling)
  intvia/__init__.py            __version__ = "0.0.0"
  intvia/py.typed
  intvia/config/__init__.py
  intvia/config/loader.py       Settings + require() (§5)
  tests/test_engine_smoke.py
  tests/test_settings.py
  tests/test_pg_smoke.py        marked pg
api/
  pyproject.toml                workspace member, not built as a wheel (§2)
  __init__.py
  tests/test_api_smoke.py
frontend/                       Vite scaffold (§6)
samples/.gitkeep                samples/private/ is git-ignored
docs/DECISIONS.md               D-001, D-002
docs/SETUP-ACCOUNTS.md          Cloudflare + Neon steps (§8)
```

Test files have distinct names (`test_engine_smoke`, `test_api_smoke`) so `mypy engine api` and pytest never see two modules with the same name.

---

## 2. Python workspace

- **Root `pyproject.toml`:** a non-package project (`[tool.uv] package = false`) that depends on both members, so one `uv sync` installs everything.
  - `[tool.uv.workspace] members = ["engine", "api"]`
  - `[dependency-groups] dev`: ruff, mypy, pytest, pytest-cov, pre-commit, `psycopg[binary]` (for the pg smoke test only).
- **`engine/`:** package `intvia`. Runtime deps in P0: `pydantic`, `pydantic-settings`. Nothing else.
- **`api/`:** member with `package = false`. TDD §2 puts `main.py` straight in `api/` and runs `uvicorn api.main:app`, so `api` is imported from the repo root rather than installed. This keeps the layout exact without build-backend tricks. Deps in P0: `intvia` (workspace). FastAPI arrives in P5.
- **Python 3.12:** `.python-version` = `3.12`. `uv sync` downloads a managed 3.12 (not installed here yet); the system 3.14 is never used.
- **`uv.lock`** committed. CI runs `uv sync --locked`, so a stale lock fails.

---

## 3. Tool config (all in root `pyproject.toml`)

| Tool | Settings |
|---|---|
| ruff | `target-version = "py312"`, `line-length = 100`; lint rules `E, W, F, I, B, UP, SIM, RUF`; `ruff format` for formatting |
| mypy | `strict = true`, `python_version = "3.12"`, `plugins = ["pydantic.mypy"]`; run as `mypy engine api` |
| pytest | `testpaths = ["engine/tests", "api/tests"]`, `pythonpath = ["."]` (so `import api` works), `addopts = "--strict-markers -m 'not real' --cov --cov-branch"` |
| markers | `pg`: needs Postgres via `TEST_DATABASE_URL`; `real`: calls real providers, never in CI (deselected by default, run with `-m real`); `slow`: long-running |
| coverage | `[tool.coverage.run] branch = true, source = ["engine/intvia", "api"]`; `[tool.coverage.report] show_missing = true`, no overall `fail_under` yet |

**logic/ 100% gate, wired now, active from P2.** CI has a step:

```
uv run coverage report --include="engine/intvia/logic/*" --fail-under=100
```

guarded by `if: hashFiles('engine/intvia/logic/*.py') != ''`. It is skipped while `logic/` doesn't exist and turns on by itself when P2 adds the first file. Same command locally.

---

## 4. Tests in P0

| Test | Checks |
|---|---|
| `test_engine_smoke.py` | `import intvia`; `__version__` is a string |
| `test_api_smoke.py` | `import api` succeeds from the repo root |
| `test_settings.py` | `require("CF_API_TOKEN", "CF_ACCOUNT_ID")` with both unset raises an error naming **both** variables; with them set it returns the values; defaults load with no `.env` (`_env_file=None`, so a real `.env` never leaks into tests) |
| `test_pg_smoke.py` (`pg`) | Connects with `TEST_DATABASE_URL` and runs `SELECT 1`. Proves the CI service container and your Neon `dev` branch both work |

Root `conftest.py`: items marked `pg` are skipped with "TEST_DATABASE_URL not set" when the variable is missing. Nothing reads `DATABASE_URL` in tests, so the Neon `main` branch can't be touched.

---

## 5. Env vars and settings loader

- **`.env.example`:** the same keys, comments and order as TDD §12, every value empty (your "no values" rule).
  - The non-secret defaults that TDD §12 shows (`LLM_PROVIDER=workers_ai`, model ids, `PORT=10000`, `ALLOWED_ORIGINS=http://localhost:5173`, `LOG_LEVEL=INFO`) move into the `Settings` class as field defaults, so an empty value still means "use the default".
  - Logged as **D-002**.
- **`engine/intvia/config/loader.py`** (the TDD's location for pydantic-settings):
  - `Settings(BaseSettings)`: every §12 variable except `VITE_API_BASE_URL` (frontend only). Secrets (`DATABASE_URL`, `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `IP_HASH_SALT`) are `str | None = None`, so importing never fails.
  - `require(*names) -> tuple[str, ...]`: called by the feature that needs them. It raises `MissingSettingError("Missing required env var(s): CF_ACCOUNT_ID, CF_API_TOKEN. Copy .env.example to .env and fill them in (see docs/SETUP-ACCOUNTS.md).")`.
  - Reads `.env` from the repo root, UTF-8.

---

## 6. Frontend scaffold (`frontend/`)

- Vite + **React 18** (pinned `^18`, since `create-vite` now defaults to 19) + TypeScript (`strict: true`, `noUncheckedIndexedAccess`).
- **Tailwind v4** through `@tailwindcss/vite`: one `@import "tailwindcss";` in `src/index.css`, no config file. Design tokens wait for P6.
- **ESLint** flat config (`typescript-eslint`, `eslint-plugin-react-hooks`, `eslint-config-prettier`). **Prettier** with defaults.
- **Vitest**: one placeholder test (`src/App.test.ts`: `App` is a function). No DOM library yet.
- `src/App.tsx` renders the text "Intvia". No pages, no router.
- Scripts:
  - `lint` = `eslint . && prettier --check .`
  - `typecheck` = `tsc -b --noEmit`
  - `test` = `vitest run`
  - `dev` and `build`
- `package-lock.json` committed. `.nvmrc` = `24` (your local Node); CI uses the same.

---

## 7. Repo hygiene, pre-commit and CI

**Windows safety**
- `.gitattributes`: `* text=auto eol=lf`. Marked `binary`: `*.png *.jpg *.jpeg *.gif *.ico *.pdf *.docx *.mp3 *.wav *.webm *.wasm *.woff *.woff2`.
- Then `git add --renormalize .` once, because your git has `core.autocrlf=true`.
- `.editorconfig`: UTF-8, LF, final newline, trim trailing whitespace (not in `*.md`). Indent: 4 for `.py`, 2 for everything else.

**`.gitignore`**
- `.venv/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`
- `.coverage`, `htmlcov/`, `node_modules/`, `dist/`
- `.env`, `.env.*`, `!.env.example`
- `samples/private/`

**`.pre-commit-config.yaml`**

| Hook | Source |
|---|---|
| `detect-private-key`, `check-added-large-files --maxkb=1024`, `end-of-file-fixer` | `pre-commit/pre-commit-hooks` (latest tag, checked at build) |
| `ruff check --fix`, `ruff format` | local, `uv run …`, so the version is the one in `uv.lock` |
| `mypy engine api` | local, `uv run mypy engine api`, `pass_filenames: false` (needs the project's deps) |
| `block-env-files` | local, `language: fail`, `files: (^|/)\.env(\..+)?$`, `exclude: (^|/)\.env\.example$`. Message: "Never commit .env files; only .env.example" |

Installed with `uv run pre-commit install`.

**`.github/workflows/ci.yml`**: runs on `push` to `phase/**` and on `pull_request`.

| Job | Steps |
|---|---|
| `python` (ubuntu-latest) | checkout → `astral-sh/setup-uv` (`enable-cache: true`) → `uv sync --locked` → `ruff check .` → `ruff format --check .` → `mypy engine api` → `pytest` → logic/ gate (§3, skipped until P2) |
| | Service `postgres:16` (user/password `postgres`, db `intvia_test`, health check `pg_isready`); env `TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/intvia_test` |
| `frontend` (ubuntu-latest, `working-directory: frontend`) | checkout → `actions/setup-node` (`node-version-file: frontend/.nvmrc`, `cache: npm`, `cache-dependency-path: frontend/package-lock.json`) → `npm ci` → `npm run lint` → `npm run typecheck` → `npm test` |

No secrets are used. Action versions are checked against their current READMEs at build time.

---

## 8. Docs

- **`README.md`** (UTF-8, LF): one-paragraph description; links to PRD, TDD, SITEMAP, BUILD_PROMPT, the master plan and SETUP-ACCOUNTS; a "Develop" block with the §9 commands.
- **`docs/DECISIONS.md`** (append-only, format from master plan §4):
  - **D-001:** Python 3.12 only; uv workspace (`engine` = package `intvia`, `api` = non-package member imported from the repo root); precedence rule (TECHNICAL_DESIGN.md wins on how, PRD.md wins on what; BUILD_PROMPT.md follows both).
  - **D-002:** `.env.example` has no values; the TDD §12 defaults live in `Settings`.
- **`docs/SETUP-ACCOUNTS.md`**:
  - **Cloudflare:** find the Account ID; create an API token with Workers AI permission only. The exact permission names are taken from Cloudflare's current docs at build time, with the source link and date.
  - **Neon:** create a project with branches `main` and `dev`; copy the pooled connection strings (`sslmode=require`).
  - **Env vars to fill:** `.env` gets `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `DATABASE_URL` (Neon `main`, used from P3 onwards). `TEST_DATABASE_URL` (Neon `dev`) is set in your shell, see open question 1.
  - **How to test each:**
    - Cloudflare: a PowerShell `Invoke-RestMethod` call to the token-verify endpoint, then one tiny Workers AI text call (a few neurons).
    - Neon: `uv run pytest -m pg` with `TEST_DATABASE_URL` set → `1 passed`.

---

## 9. Exit check

Run in PowerShell from `C:\Intvia`. Every command must exit 0.

| Command | Expected output (last line) |
|---|---|
| `uv sync` | `Installed N packages …` (first run also downloads CPython 3.12) |
| `uv run ruff check .` | `All checks passed!` |
| `uv run ruff format --check .` | `N files already formatted` |
| `uv run mypy engine api` | `Success: no issues found in N source files` |
| `uv run pytest` | `5 passed, 1 skipped` (the pg test is skipped without `TEST_DATABASE_URL`; with it set: `6 passed`) plus a coverage table |
| `cd frontend` | — |
| `npm ci` | `added N packages …` |
| `npm run lint` | `All matched files use Prettier code style!` |
| `npm run typecheck` | no output |
| `npm test` | `Test Files  1 passed (1)` / `Tests  1 passed (1)` |
| `cd ..` | — |

Also:
- `uv run pre-commit run --all-files`: every hook `Passed`.
- **Negative check:** create `.env`, `git add -f .env`, `git commit` → blocked by `block-env-files`. Then unstage and delete it.
- **CI:** push `phase/P0-repo-tooling` → both jobs green, and the pg test **runs** (not skipped) in the `python` job.
- `README.md` reads as UTF-8 (`file README.md` → `UTF-8 text`).

Then: `docs/plan/P0-REPORT.md` + local commit, and wait for "next".

---

## 10. Commits (on `phase/P0-repo-tooling`)

1. `chore: add gitattributes, editorconfig, gitignore; renormalize line endings`
2. `docs: rewrite README in UTF-8; add DECISIONS and SETUP-ACCOUNTS`
3. `chore(python): uv workspace with intvia and api packages, tool config, smoke tests`
4. `feat(config): settings loader that names missing env vars`
5. `chore(frontend): Vite + React 18 + TS + Tailwind + ESLint + Prettier + Vitest scaffold`
6. `chore: pre-commit hooks`
7. `chore(ci): GitHub Actions for python and frontend`
8. `docs(plan): P0 report`

---

## 11. Open questions (defaults apply if you don't answer)

1. **`TEST_DATABASE_URL` is not in TDD §12.** You asked for `.env.example` exactly as §12, so I'd leave it out and document it in SETUP-ACCOUNTS (set it in your shell or a user env var). Alternative: add `TEST_DATABASE_URL=` under a `# Tests` comment and log it as a deviation. **Default: leave it out.**
2. **`psycopg[binary]` as a dev dependency in P0**, only for the pg smoke test. It joins the engine's runtime deps in P3 anyway (`PostgresSaver`). **Default: include it.**
