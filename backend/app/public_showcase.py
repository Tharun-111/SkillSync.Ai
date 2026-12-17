"""Stateless, read-only public showcase. Never imports the workspace or its database."""
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse

from . import live_jobs

ROOT = Path(__file__).resolve().parents[2]
app = FastAPI(title="SkillSync AI_tn01 public showcase", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def public_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.update({
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    })
    return response


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
@app.api_route("/skillsync-ai-tn01", methods=["GET", "HEAD"], include_in_schema=False)
def index():
    return FileResponse(ROOT / "showcase" / "index.html", media_type="text/html")


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "public-showcase", "accounts": False, "uploads": False}


@app.get("/api/jobs/recommendations")
async def jobs(q: str = Query("", max_length=100), location: str = Query("India", max_length=80),
               internships_only: bool = False):
    checked_at, rows, sources = await live_jobs.snapshot()
    matches, total = live_jobs.find_postings(rows, role="", query=q, location=location.strip(),
                                           internships_only=internships_only, target_only=False)
    return {"checked_at": checked_at, "sources": sources, "jobs": matches, "total": total,
            "refresh_seconds": live_jobs.CHECK_SECONDS}


# Expose only the particular static assets used by the showcase, never the
# workspace application or repository. No database or application keys.
assets = {
    "theme.css": ROOT / "frontend" / "css" / "styles.css",
    "showcase.css": ROOT / "showcase" / "showcase.css",
    "showcase.js": ROOT / "showcase" / "showcase.js",
    "gap-learning.js": ROOT / "frontend" / "js" / "gap-learning.js",
    "application-studio.js": ROOT / "frontend" / "js" / "application-studio.js",
}


@app.api_route("/assets/{name}", methods=["GET", "HEAD"], include_in_schema=False)
def asset(name: str):
    from fastapi import HTTPException
    if name not in assets:
        raise HTTPException(404, "Not found")
    media = "text/css" if name.endswith(".css") else "text/javascript"
    return FileResponse(assets[name], media_type=media)
