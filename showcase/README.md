# SkillSync AI_tn01 public showcase
Separate, read-only Render Free service. Start in the repository root with:
`python -m uvicorn app.public_showcase:app --app-dir backend --host 0.0.0.0 --port "$PORT" --no-access-log --ws none`.
Install `backend/requirements-showcase.txt`; HTTP health path `/api/health`.
Disable automatic deploys. No database URL, app secret or service credentials
should be added. The showcase app exposes no sign-in, signup, profile, uploads
or tracker routes. It serves only listed static assets and current listings from
the same reviewed public boards as the private pilot. The sample workflow and
DOCX happen locally against fixed fictional profiles. The private workspace is
separate and remains locked.
