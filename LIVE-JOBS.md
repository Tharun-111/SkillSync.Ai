# Live job recommendations (private workspace)

The Job Matches view checks publicly listed openings from verified employer
boards: Stripe, Twilio, Elastic, MongoDB, Druva, Rubrik (Greenhouse), and Sprinto
(Lever). The selected profile role, search terms, location and other SkillSync
data never leave the application. Matching is title-based, not an eligibility
decision. Always read the original job posting before applying.

A board snapshot is shared across users for up to two minutes to bound requests
to employers; the UI shows the actual last-check time and sources that could
not be checked. Failed sources have no stale/sample fallback. The app sends
bounded GET requests to the public ATS endpoints only; it does not fetch a
user-supplied URL or send any application. Application Practice remains a
separate simulation and is not a source for recommendations.

LinkedIn opens directly when the user chooses to search there. LinkedIn
postings do not enter this feed absent an approved integration. The public
sample demo and its sample-based screens were not redeployed.

No API key is needed for the reviewed public board endpoints. Configure
`SKILLSYNC_LIVE_JOB_BOARDS` to a comma-separated subset of the following
keys to narrow deployment scope: `stripe,twilio,elastic,mongodb,druva,rubrik,sprinto`.
Only these known keys are accepted, not URLs; an empty value disables sources.
Add new boards in the reviewed allowlist in `backend/app/live_jobs.py` only
after verifying the original company board and its public integration terms.

Official references: [Greenhouse Job Board API](https://docs.greenhouse.io/job-board),
[Lever Postings API](https://github.com/lever/postings-api),
[LinkedIn User Agreement](https://www.linkedin.com/legal/user-agreement).
