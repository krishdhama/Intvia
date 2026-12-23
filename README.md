# Intvia

Intvia is a free, voice-first mock interviewer for software roles (Intern, SDE-1, SDE-2). You upload a resume and a job description, then talk through a 30-minute adaptive interview. At the end you get an evidence-based report. Video stays in your browser.

[Open the live Intvia interview site](https://intvia.pages.dev) · [Check API health](https://intvia-api.onrender.com/api/health)

Project maintainers can view site traffic in [Cloudflare Web Analytics](https://dash.cloudflare.com/?to=/:account/web-analytics) and interview API activity under **intvia-api → Logs** in the [Render dashboard](https://dashboard.render.com/).

## Docs

- [PRD](docs/PRD.md): what Intvia does and why
- [Technical design](docs/TECHNICAL_DESIGN.md): how it works
- [Sitemap](docs/SITEMAP.md): pages and routes
- [Build prompt](docs/BUILD_PROMPT.md): engineering brief
- [Master plan](docs/plan/00-MASTER-PLAN.md): phases and status
- [Decisions](docs/DECISIONS.md): append-only decision log
- [Account setup](docs/SETUP-ACCOUNTS.md): Cloudflare Workers AI and Neon

Precedence: TECHNICAL_DESIGN.md wins on how, PRD.md wins on what; BUILD_PROMPT.md follows both.

## Develop

Needs [uv](https://docs.astral.sh/uv/) and Node 24. `uv sync` downloads Python 3.12 if it is missing.

```powershell
uv sync
uv run pre-commit install
uv run ruff check .
uv run ruff format --check .
uv run mypy engine api
uv run pytest                 # `pg` tests are skipped unless TEST_DATABASE_URL is set

cd frontend
npm ci
npm run lint
npm run typecheck
npm test
```

Copy `.env.example` to `.env` and fill it in (see [Account setup](docs/SETUP-ACCOUNTS.md)). Never commit `.env`.
