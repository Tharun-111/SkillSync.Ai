# SkillSync AI — Evidence-Driven Career Intelligence

> Don't just claim a skill. Prove it with evidence.

A full-stack web app: students upload a resume, link GitHub projects, pick a target role, see evidence-based
skill gaps, complete graded challenges, and get job matches (with optional auto-apply at a match threshold).

## Run it

**Option A: local (Python 3.10+)**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://localhost:8000. FastAPI serves both the API (`/api`) and the UI. API docs: http://localhost:8000/docs

## Run as a desktop app (Windows)

The desktop app wraps the existing frontend in a native window. Start the FastAPI backend first using the local instructions above, then in another terminal from the project root:

```powershell
npm install
npm run desktop
```

By default, the desktop app connects to `http://127.0.0.1:8000`. To connect it to a different backend, set `SKILLSYNC_API_BASE` before launching. To create a Windows installer, run `npm run desktop:dist`; the installer is written to `dist/desktop`.

**Option B: Docker**
```bash
docker compose up --build
```

Copy `.env.example` to `.env` (or export the variables) to change settings. Set a real `SECRET_KEY` before deploying.

**Tests:** `cd backend && pytest`

## Build an Android APK

The Android app bundles the frontend and connects to a separately hosted FastAPI backend. Deploy the backend with a public HTTPS URL first; the API must be reachable at `<backend-url>/api`. Android cannot use your computer's `localhost` as the backend.

Install Node.js 20+, Java JDK 21, and Android Studio with the Android SDK/platform tools. From the project root, run these commands in PowerShell:

```powershell
npm install
$env:SKILLSYNC_API_BASE = "https://your-backend.example.com"
npm run android:apk
```

The first build generates the native Android project. The debug APK is written to `android/app/build/outputs/apk/debug/app-debug.apk`. Set `SKILLSYNC_API_BASE` to your backend's HTTPS base URL (without `/api`); the build stops with an error if it is missing or invalid. The bundled UI uses the `https://localhost` origin, which is allowed by the FastAPI CORS configuration.

## Structure
```
backend/
  app/
    main.py          FastAPI app, serves /api and the frontend
    config.py        env settings
    database.py      SQLAlchemy engine/session (SQLite default; set DATABASE_URL for Postgres)
    models.py        User, Skill, Evidence, Submission, Application
    schemas.py       request validation (Pydantic)
    security.py      PBKDF2 password hashing + JWT auth
    catalog.py       roles, challenges (with repo checks), jobs, skill keywords
    services.py      skill credit, gap analysis, job matching, auto-apply, resume/GitHub parsing
    evaluator.py     rule-based challenge grader
    github.py        read-only GitHub client
    routers/         auth, profile, career, challenges
  tests/             API tests
frontend/
  index.html, css/styles.css
  js/api.js          fetch client: one method per endpoint
  js/ui.js           reusable components
  js/pages.js        the 14 pages
  js/app.js          actions + hash router
```

## How the evidence model works
- **Resume** claims are low-strength evidence (capped below Intermediate).
- **GitHub** repos are read via the public API; detected skills gain credit and a `GitHub` source.
- **Challenges**: a submitted public repo is checked against rules (Dockerfile, endpoints, tests, README, ...).
  Scores of 50% or more credit the challenge's skills and add an `Assessment` source.
- A skill is **Verified** when it has 2+ independent evidence sources.
- **Job match** = average of `min(skill level / 60, 1)` over a job's required skills.
- **Auto-apply** (off by default): applies to jobs at or above your threshold, within a daily cap, never twice to
  the same role. Applications can be withdrawn.

## API (all under `/api`, JWT bearer auth except `/auth/*`)
| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | returns `{token}` |
| GET/PUT | `/me` | profile |
| POST | `/resume` | upload PDF/DOCX/TXT, extract skills |
| GET | `/skills` | skill profile |
| GET/POST | `/evidence` | list / add GitHub, project, certificate |
| GET | `/roles`, PUT `/target` | roles with readiness, set target |
| GET | `/analysis?role=` | skill-gap analysis |
| GET | `/challenges`, `/challenges/{id}` | personalized challenges |
| POST | `/challenges/{id}/submit` | grade a repo `{repo_url, notes}` |
| GET | `/evaluations/{id or latest}` | evaluation results |
| GET | `/jobs` | ranked job matches |
| GET/PUT | `/auto-apply` | `{on, min, cap}` |
| GET/POST | `/applications`, POST `/applications/{id}/withdraw` | application history |

## Production to-do
- Replace the static job list in `catalog.py` with a real job feed, and make "apply" call the job board or ATS.
- Add Alembic migrations and use Postgres.
- Add rate limiting, email verification and password reset.
- The grader is rule-based; plug an LLM reviewer into `evaluator.evaluate` (keep the return shape).
- `EVAL_MODE=simulated` gives deterministic offline grading for demos and tests.
