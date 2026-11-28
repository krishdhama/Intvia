# Account setup

You need two free accounts before P1 (Cloudflare) and P3 (Neon). Neither needs a card. Render and Cloudflare Pages are only needed in P10 and are not covered here.

Sources were read on 2026-11-26. Check them again if a screen looks different.

---

## 1. Cloudflare Workers AI

Source: <https://developers.cloudflare.com/workers-ai/get-started/rest-api/>

1. Log in to the Cloudflare dashboard and open **Workers AI** (under *AI* in the sidebar).
2. Select **Use REST API**.
3. Under **Get Account ID**, copy the **Account ID**. This is `CF_ACCOUNT_ID`.
4. Select **Create a Workers AI API Token**. Review the prefilled information, then select **Create API Token** and **Copy API Token**. This is `CF_API_TOKEN`. It is shown only once.
   - The prefilled token has exactly the Workers AI permissions. If you build a **custom** token instead, Cloudflare's page says it needs both **`Workers AI - Read`** and **`Workers AI - Edit`**, and nothing else (TDD §12: "token scoped to Workers AI only").
5. Put both values in `.env` (step 3 below).

## 2. Neon Postgres

Sources: <https://neon.com/docs/manage/branches>, <https://neon.com/docs/connect/connection-pooling>

1. Sign up at neon.com and create a project in a region close to where Render will run (for example a US-East or EU region; pick one and keep it).
   - A project created in the Console names its default branch `production`, not `main`. Rename it to **`main`** (Branches → the branch → rename) so it matches the plan. If you keep `production`, treat it as "main" everywhere below.
2. Create the **`dev`** branch:
   1. In the project, select **Branches** in the sidebar, then **New branch**.
   2. **Parent branch:** `main`.
   3. **Name:** `dev`.
   4. **Include:** *Current data* (or *Schema only*; the database is empty either way).
   5. **Untick "Automatically delete branch after"**. It is ticked by default with 1 day, which would delete `dev` tomorrow.
   6. Select **Create**.
3. Get the connection strings: select **Connect** in the top bar, then choose the branch, database and role.
   - Keep **Connection pooling** on (the default). The host then contains `-pooler`, for example `ep-xxx-pooler.us-east-2.aws.neon.tech`.
   - The string ends in `?sslmode=require`.
   - Copy one string for branch **`main`** → `DATABASE_URL`.
   - Copy one string for branch **`dev`** → `TEST_DATABASE_URL`.

> Tests only ever read `TEST_DATABASE_URL`. Never put the `main` branch string there.

## 3. Fill `.env`

```powershell
Copy-Item .env.example .env
notepad .env
```

| Variable | Value | Needed from |
|---|---|---|
| `CF_ACCOUNT_ID` | Account ID from §1 step 3 | P1 |
| `CF_API_TOKEN` | Token from §1 step 4 | P1 |
| `DATABASE_URL` | Neon `main` pooled string | P3 |
| `TEST_DATABASE_URL` | Neon `dev` pooled string | now (pg tests) |
| `IP_HASH_SALT` | Any long random string, e.g. the output of `uv run python -c "import secrets; print(secrets.token_hex(32))"` | P5 |

Leave every other variable empty: the defaults from TDD §12 apply (D-002). `.env` is git-ignored, and pre-commit blocks it if you try to commit it.

## 4. Test them

Load `.env` into the current PowerShell session first (empty lines are skipped):

```powershell
Get-Content .env | Where-Object { $_ -match '^\s*([A-Z_]+)=(.+)$' } | ForEach-Object { Set-Item "env:$($Matches[1])" $Matches[2] }
```

**Cloudflare token.** Expect `status : active` inside `result`. A token created under *Manage account → Account API Tokens* is account-owned; verify it with:

```powershell
(Invoke-RestMethod -Uri "https://api.cloudflare.com/client/v4/accounts/$env:CF_ACCOUNT_ID/tokens/verify" -Headers @{ Authorization = "Bearer $env:CF_API_TOKEN" }).result
```

A token created under *My Profile → API Tokens* is user-owned; verify it with `https://api.cloudflare.com/client/v4/user/tokens/verify` instead (same header).

Source: <https://developers.cloudflare.com/api/resources/accounts/subresources/tokens/methods/verify>

**Cloudflare Workers AI call.** This costs a handful of neurons out of the free 10,000 per day. Expect `success : True` and a short reply in `result.response`.

```powershell
$body = @{ prompt = "Reply with the single word: ok" ; max_tokens = 5 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "https://api.cloudflare.com/client/v4/accounts/$env:CF_ACCOUNT_ID/ai/run/@cf/meta/llama-3.1-8b-instruct" -Headers @{ Authorization = "Bearer $env:CF_API_TOKEN" } -ContentType "application/json" -Body $body
```

(The model in this example is the one from Cloudflare's getting-started page; P1 tests the project's real models.)

**Neon `dev` branch.** Expect `1 passed` (the `SELECT 1` smoke test). Other tests are deselected.

```powershell
uv run pytest -m pg
```

`DATABASE_URL` (the `main` branch) is not tested here on purpose: nothing uses it before P3.
