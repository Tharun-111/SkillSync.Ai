# SkillSync AI — Evidence-Driven Career Intelligence

## Live demo

[Open SkillSync AI](https://skillsync-ai-tn01.onrender.com/) without an account. Browse current listings from selected employer boards, filter for internships, try a fictional skill-gap roadmap and quiz, and download a sample résumé (DOCX).

**Apply opens the employer’s site. SkillSync does not submit applications.** The feed is not exhaustive and does not include LinkedIn or Workday. The showcase does not accept real accounts, résumés or private profile data.

## Local workspace

SkillSync helps students turn project and résumé evidence into a skill profile, compare it with a target role, and track real job applications in one private workspace. It does **not** apply to jobs for you.

| Workflow | What it does |
|---|---|
| Skill profile | Extract skills from a résumé, add evidence, and compare gaps against a target role. |
| Practice | Explore sample job matches and complete rule-based repository challenges. |
| My Job Tracker | Save real job links and move each opportunity from Saved to Applied, Interviewing, Offer, or Closed. |

## Quick start

Use Python 3.10+ from a clean checkout. The FastAPI server serves both the web UI and API.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
EVAL_MODE=simulated python -m uvicorn app.main:app --reload
```

Open [the app](http://localhost:8000), [API docs](http://localhost:8000/docs), or [health check](http://localhost:8000/api/health). On Windows PowerShell, set `$env:EVAL_MODE = "simulated"` before the last command.

**Two-minute demo:** Register a test account, open **My Job Tracker**, save a sample posting using `https://example.com/jobs/analyst`, set it to Interviewing, reload, and check that the change stayed saved. Edit or remove the test posting. Use sample files rather than a real résumé when evaluating a hosted demo.

### Docker

From the repository root, run `docker compose up --build` and open [localhost:8000](http://localhost:8000). Compose stores the local SQLite file in a named volume. Copy `.env.example` to `.env` to override defaults; never commit actual credentials.

## Run as a desktop app (Windows)

The desktop app wraps the existing frontend in a native window. Start the FastAPI backend first using the local instructions above, then in another terminal from the project root:

```powershell
npm install
npm run desktop
```

By default, the desktop app connects to `http://127.0.0.1:8000`. To connect it to a different backend, set `SKILLSYNC_API_BASE` before launching. To create a Windows installer, run `npm run desktop:dist`; the installer is written to `dist/desktop`.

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
    models.py        User, Skill, Evidence, Submission, Application, Opportunity
    schemas.py       request validation (Pydantic)
    security.py      PBKDF2 password hashing + JWT auth
    catalog.py       roles, challenges (with repo checks), jobs, skill keywords
    services.py      skill credit, gap analysis, job matching, auto-apply, resume/GitHub parsing
    evaluator.py     rule-based challenge grader
    github.py        read-only GitHub client
    routers/         auth, profile, career, challenges, opportunities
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
- **Practice auto-apply** (off by default): records sample applications at or above your threshold, within a daily cap, never twice for the same sample role. No employer is contacted.

## Use the job tracker

1. Create an account and open **My Job Tracker**.
2. Save a real posting with its role title, company and HTTP(S) link.
3. Use **Open posting** to apply directly on the employer's site. Return to the tracker and edit the stage as it changes: Saved, Applied, Interviewing, Offer, or Closed.
4. Edit or remove a record at any time. Records are visible only to the signed-in account.

**Job Matches** and **Application Practice** use a sample catalog; they do not submit applications. The actual tracker never downloads the posting, sends résumé data, or contacts any employer.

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
| GET/POST | `/applications`, POST `/applications/{id}/withdraw` | sample application history; nothing is sent |
| GET/POST | `/opportunities` | list and create your private real-posting records |
| PUT/DELETE | `/opportunities/{id}` | update role, company, posting URL or stage; or remove a record |

## Verify changes

```bash
(cd backend && python -m pytest -q)
node --test frontend/tests/tracker.test.cjs
```

The API suite checks authenticated access, persistence, input validation and cross-account isolation for job records. The frontend suite exercises form payloads and tracker rendering. Run the two-minute demo against a started server as a final smoke check. These tests do not validate a Windows build, Android APK, live GitHub grading or hosting.

## Hosting checklist

1. Install with `python -m pip install -r backend/requirements.txt` and start with `python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port "$PORT"` from the repository root.
2. Set a long random `SECRET_KEY` via the host's secret settings. Do not deploy with the development default.
3. Use a persistent database for any real accounts and job records. The default SQLite file is fine locally; on an ephemeral free instance, treat it as resettable and use only sample data.
4. Use `EVAL_MODE=simulated` for a repeatable demo. Live repository grading uses public GitHub data and is subject to GitHub rate limits; `GITHUB_TOKEN` is optional and must be kept private.
5. Check `/api/health` and repeat the tracker smoke check over HTTPS before sharing a live link.

Production still needs schema migrations, account recovery, abuse controls, and a review of résumé and personal-data handling. The job tracker stores links privately; it never contacts employers.

## Career coach and hosting

The Career Coach shows four tools: a study roadmap, portfolio project planner, interview
practice, and application preparation. The built-in planner uses the selected role and
measured skill gaps. It is deterministic, not an LLM. Resume extraction uses curated
keyword patterns, skill scoring and job matching use explicit rules, and challenge
evaluation checks repository evidence. A coach answer never changes the underlying
scores or applies to jobs.

For an optional cloud coach, set the key and a supported model ID for OpenAI, Google
Gemini, Anthropic, or OpenRouter using the variables in `.env.example`. Also set
`COACH_ALLOWED_EMAILS` to a comma-separated list of authorized account emails. Leave
unused providers blank. Configure provider-side billing limits; the app also limits
calls per process. Models are selected per plan. The app requires explicit consent and
sends only the target role, numeric skill levels and requested planning task. It does
not send uploaded files, profile contact information, or job tracker records. Keep
provider keys out of Git; no key or live provider test is needed for the built-in planner.

**Original scripted sample workspace (not the linked live showcase):** Start with `sh scripts/start-demo.sh`. This creates an
isolated fictional workspace with no real login, résumé upload, or repository
submission. Cloud model calls are off. Tracker changes in the public demo are for
practice and can disappear after the service restarts. Do not enter private data there.

**Personal workspace:** Use the normal backend command, not the demo script.
For hosting with real data (`SKILLSYNC_HOSTED=1`), configure HTTPS with your host,
a stable strong `SECRET_KEY`, and persistent PostgreSQL via
`DATABASE_URL=postgresql+psycopg://...`. Set up backups and test recovery and
account administration before inviting other users. The public sample deployment
does not provision or verify a production database. Android and desktop wrappers
are separate distributions; a web deployment does not publish either wrapper.

### Application Studio: matching and résumé preparation

Save a posting in **My Job Tracker**, then open **Application Studio**. Copy the
required skills from the posting, confirm which skills you actually have, and
enter your own project, experience, and education details. The feature compares
the two skill lists, prioritizes matching experience, previews a one-column
résumé, and exports an editable DOCX. It also drafts an unsent application
message. Neither output invents qualifications or guarantees an ATS result.

Draft inputs are processed in the browser and not saved or sent. Review the
draft and verify the employer link before continuing to the employer's site.
Application Studio does not fetch the pasted posting, submit applications, or change tracker status automatically. The separate public showcase reads selected employer boards; its practice tools use fictional data and never submit an application.

Run `node --test frontend/tests/*.test.cjs` for the tracker and Application
Studio checks.
