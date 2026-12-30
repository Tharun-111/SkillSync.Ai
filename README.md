# SkillSync AI — Evidence-Driven Career Intelligence

> Don't just claim a skill. Prove it with evidence.

## Live demo

[Open SkillSync AI](https://skillsync-ai-tn01.onrender.com/) without an account. Browse current listings from selected employer boards, filter for internships, try a fictional skill-gap roadmap and quiz, and download a sample résumé (DOCX).

**Apply opens the employer’s site. SkillSync does not submit applications.** The feed is not exhaustive and does not include LinkedIn or Workday. The showcase does not accept real accounts, résumés or private profile data.

## Local prototype

This branch contains the original local prototype: résumé and GitHub evidence, skill-gap analysis, graded practice challenges, and matching against a sample job catalog. The [public showcase source](https://github.com/Tharun-111/SkillSync.Ai/tree/career-studio-public-showcase) is on a separate branch.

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
    services.py      skill credit, gap analysis, sample job matching and applications, resume/GitHub parsing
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
- **GitHub** repos are read via the public API and anonymous raw file requests; detected skills gain credit and a `GitHub` source. Public repository visibility is required and source files are inspected at a single resolved commit.
- **Challenges**: a submitted public repo is checked against rules (Dockerfile, endpoints, tests, README, ...).
  Scores of 50% or more credit the challenge's skills and add an `Assessment` source.
- A skill is **Verified** when it has 2+ independent evidence sources.
- **Job match** = average of `min(skill level / 60, 1)` over a job's required skills.
- **Application simulation** (off by default): records matches from the sample catalog in the local app. It does not contact employers.

## Public repository evidence safety

This branch hardens the local prototype's GitHub evidence and challenge-grading path. The public showcase and existing live versions remain separate.

```text
Submitted GitHub repository URL
  → validate owner and repository
  → require public visibility in API metadata
  → resolve default branch to immutable commit SHA
  → read the complete file tree at that commit
  → fetch selected regular files anonymously at that same commit
  → score evidence with the local rules (never execute submitted code)
```

- Private/internal or incomplete privacy metadata is rejected **before** reading the file tree or languages. A rejected evidence submission or challenge cannot record credit or a submission.
- The optional server `GITHUB_TOKEN` is used only for GitHub API requests. Raw file requests are anonymous, never include the token, and never follow redirects. Use a least-privilege token without private repository access and never place it in source control. The client is not production authorization or a substitute for that token policy.
- Source reads are streamed and capped at 20,000 bytes per selected file, and only files in the inspected tree are eligible. Symlinks and ambiguous path segments are skipped. A truncated tree is rejected rather than graded as if it were complete.
- Grading remains heuristic: a public repository containing keywords and expected paths does not prove the candidate wrote it, nor that its code works. An unavailable raw file contributes no evidence.

### Verification

From the repository root, set up the local Python environment as above, then:

```bash
cd backend
python -m pytest -q
```

The upgrade passes **28 automated tests** (7 existing, 21 additional regression cases). The new tests exercise the live application route handlers through FastAPI's TestClient, with a fictional account/database, deterministic mocked GitHub HTTP responses and a dummy token. They cover public evidence and challenge submission, blocked private/internal repositories, missing visibility, token isolation across hosts, invalid URLs and commit references, redirect refusals, snapshot consistency, bounded streamed reads, and no saved credit after a rejected request. No real private repositories, account credentials, production database, or network grading calls are used by the tests. The existing local development secret is not production-safe; configure a strong `SECRET_KEY` before deploying.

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
| GET/PUT | `/auto-apply` | sample application settings: `{on, min, cap}` |
| GET/POST | `/applications`, POST `/applications/{id}/withdraw` | sample application history |

## Production to-do
- The local prototype uses a sample catalog; the separate public showcase reads selected live employer boards.
- Add Alembic migrations and use Postgres.
- Add rate limiting, email verification and password reset.
- The grader is rule-based; plug an LLM reviewer into `evaluator.evaluate` (keep the return shape).
- `EVAL_MODE=simulated` gives deterministic offline grading for demos and tests.
