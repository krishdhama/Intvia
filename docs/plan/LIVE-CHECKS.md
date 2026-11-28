# Live checks for the owner

Everything here needs a real account, key, database, microphone or browser, so the unattended build wrote and faked it but never ran it.

**Before you start:** copy `.env.example` to `.env` and fill it in (`docs/SETUP-ACCOUNTS.md`), then load it in PowerShell:

```powershell
Get-Content .env | Where-Object { $_ -match '^\s*([A-Z_]+)=(.+)$' } | ForEach-Object { Set-Item "env:$($Matches[1])" $Matches[2] }
```

Real-provider tests use the marker `real` (deselected by default). Postgres tests use `pg` and need `TEST_DATABASE_URL` (Neon `dev` branch, never `main`).

Run the sections in order. Tick each box and paste results into `docs/DECISIONS.md` where a step says so.

---
