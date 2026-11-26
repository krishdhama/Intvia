# P0 report: Repo and tooling

| | |
|---|---|
| Date | 2026-11-26 |
| Branch | `phase/P0-repo-tooling` (local only, not pushed) |
| Plan | `docs/plan/P0-repo-tooling.md` (approved 2026-11-26) |
| Result | **Exit check passes locally.** CI and the `pg` test are pending your actions (below) |

---

## 1. Results

Exit check, run in PowerShell from `C:\Intvia`:

| Command | Output |
|---|---|
| `uv sync` | `Resolved 37 packages` / `Checked 35 packages` (first run downloaded CPython 3.12.16) |
| `uv run ruff check .` | `All checks passed!` |
| `uv run ruff format --check .` | `11 files already formatted` |
| `uv run mypy engine api` | `Success: no issues found in 8 source files` |
| `uv run pytest` | `6 passed, 1 skipped` (the skip is the `pg` test: no `TEST_DATABASE_URL`) |
| `npm ci` | `found 0 vulnerabilities` |
| `npm run lint` | `All matched files use Prettier code style!` (ESLint: no output) |
| `npm run typecheck` | no output, exit 0 |
| `npm test` | `Tests  1 passed (1)` |

Other checks:

| Check | Result |
|---|---|
| `uv run pre-commit run --all-files` | All hooks `Passed` (`block-env-files`: no files to check) |
| `.env` negative check | `git add -f .env` + `git commit` → blocked: "Never commit .env files; only .env.example…". The commit was not created and the file was removed |
| CI steps run locally with the workflow's exact commands (`uv sync --locked` …) | All pass. The logic/ coverage step is skipped (no `logic/` yet), as designed |
| `uvx --from actionlint-py actionlint .github/workflows/ci.yml` | Clean (actionlint 1.7.12) |
| `npm run build` | Builds (140 kB JS, 4.4 kB CSS) |
| `README.md` encoding | UTF-8 (pure ASCII content), LF |

Commits on the branch:

1. `dede608` chore: gitattributes, editorconfig, gitignore (+ the P0 plan)
2. `f59d71b` docs: README UTF-8, DECISIONS, SETUP-ACCOUNTS
3. `e311f93` chore(python): uv workspace, tool config, smoke tests
4. `04bfe1c` feat(config): settings loader + `.env.example`
5. `be208b4` chore(frontend): scaffold
6. `f386839` chore: pre-commit hooks
7. `b792ea9` chore(ci): GitHub Actions
8. this report

## 2. External facts (read 2026-11-26)

| Item | Value | Source |
|---|---|---|
| Workers AI token permissions | `Workers AI - Read` and `Workers AI - Edit` (or the dashboard's prefilled "Create a Workers AI API Token") | developers.cloudflare.com/workers-ai/get-started/rest-api/ |
| Token verify endpoint | `/user/tokens/verify` confirmed. The account-token variant is **[VERIFY]**: not on the pages read | developers.cloudflare.com/fundamentals/api/troubleshooting/ |
| `actions/checkout` | v7 (latest v7.0.1) | github.com/actions/checkout/releases |
| `astral-sh/setup-uv` | v10.4.0, `enable-cache` input | github.com/astral-sh/setup-uv |
| `actions/setup-node` | v7 (latest v7.1.0), `node-version-file`, `cache`, `cache-dependency-path` | github.com/actions/setup-node |
| `pre-commit-hooks` | v6.0.0 | github.com/pre-commit/pre-commit-hooks/releases |
| Neon branching and pooling | New-branch dialog ("Automatically delete branch after" ticked by default, 1 day); pooled host has `-pooler` | neon.com/docs/manage/branches, neon.com/docs/connect/connection-pooling |

## 3. Deviations from the plan

| # | Deviation | Why |
|---|---|---|
| 1 | **TypeScript `~6.0.3`**, not the latest 7.0.2 | `typescript-eslint` 8.74 declares a peer range of `typescript >=4.8.4 <6.1.0`. Revisit when typescript-eslint supports TS 7 |
| 2 | Ruff excludes `docs/` | The current ruff also formats Python blocks inside Markdown and wanted to rewrite TDD/BUILD_PROMPT code samples. The docs are specs, not code |
| 3 | `[tool.ruff.lint.isort] known-first-party = ["intvia", "api"]` | `intvia` is installed, so ruff took it for third-party and mis-sorted imports |
| 4 | Pytest count is **6 passed**, not 5 | Added one settings test: an empty env value falls back to the TDD default (D-002 relies on it) |
| 5 | `*.tsbuildinfo` added to `.gitignore` | `tsc -b` writes it even with `--noEmit` |
| 6 | `end-of-file-fixer` changed 2 existing docs | `docs/suggestions.md` and `docs/archive/PRD-v1-superseded.md` gained a final newline. Whitespace only |
| 7 | `setup-uv` pinned to the exact tag `v10.4.0`, with `enable-cache: true` set explicitly | Its default is `auto` (also on). Explicit matches the plan |
| 8 | `SETUP-ACCOUNTS.md` tells you to rename Neon's default branch `production` → `main` | Neon's docs say Console-created projects call it `production`. The plan and tests say `main` |
| 9 | A blank line appeared at the top of `README.md` after it was committed, from something other than my edits. I reverted it with `git checkout -- README.md` | Cause unknown (maybe an editor). Nothing else was affected |

No [ASSUMPTION] entries were needed in P0 beyond D-001 to D-003.

## 4. PENDING USER ACTIONS (in order)

1. **Create the Cloudflare Workers AI token** and note the Account ID: `docs/SETUP-ACCOUNTS.md` §1.
2. **Create the Neon project, rename its default branch to `main`, and add the `dev` branch.** Untick auto-delete. See §2.
3. **Fill `.env`** (`Copy-Item .env.example .env`): `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `DATABASE_URL` (Neon `main`), `TEST_DATABASE_URL` (Neon `dev`). See §3.
4. **Test them** (§4): Cloudflare token verify → `status : active`; for an account token, check the [VERIFY] note. Then `uv run pytest -m pg` → `1 passed`.
5. **Push and check CI:** `git push -u origin phase/P0-repo-tooling`. Confirm both jobs are green and that the `python` job's pytest says `7 passed` (the pg test runs against the service container).
6. Reply "next" (or review P2, which is built on top of this branch).
