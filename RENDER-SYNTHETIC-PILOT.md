# SkillSync: separate, synthetic-only Render pilot

This is not a production deployment. Keep the sample service, default branch, and
KalviMS untouched. Do not enter real profiles or résumés.

Create a new Render Free Python web service in the approved workspace. Use this
branch, no root directory override, and disable automatic deploys. Set:

- Build: `python -m pip install -r backend/requirements.txt`
- Start: `cd backend && python -m uvicorn app.pilot_gate:create_app --factory --host 0.0.0.0 --port "$PORT" --no-access-log --ws none`
- Platform health check: default TCP. Neither the API nor application diagnostics are unauthenticated.
- `PILOT_ORIGIN`: exact HTTPS origin allocated to this service, no trailing slash.
- `SECRET_KEY`: a fresh, strong randomly generated platform secret, at least 32 characters.
- `PILOT_PASSWORD_SHA256`: SHA-256 hex digest of a separate randomly generated,
  at least 32-character access code. Never reuse an account password or store the
  access code or any live environment values in Git.
- Leave `SKILLSYNC_RESTRICTED_INGRESS_VERIFIED` unset and do not attach a database initially.

The sole listener starts in gate-only mode. Verify externally that signed-out,
wrong-code, and wrong-origin requests cannot reach the UI, API, or static files.
A correct code should navigate to a response saying the workspace is still disabled.
Only then configure the dedicated Neon Free database with a per-app connection URL
in Render secrets and PostgreSQL `sslmode=verify-full` with a trusted root store.
Do not paste the URL into chat or logs. After verification, enable
`SKILLSYNC_RESTRICTED_INGRESS_VERIFIED=1` and redeploy. The launcher forces simulated
challenge evaluation and removes configured model-provider keys. Re-check the
denied routes and test separate fictional users, the resume and DOCX flow, and
restart persistence before sharing the test link. Test backup and restore before
relying on the database. Neon Free's endpoint is not network private.
