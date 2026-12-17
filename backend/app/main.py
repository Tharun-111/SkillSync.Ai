from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from starlette.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import models  # noqa: F401  (registers tables)
from .config import settings
from .database import Base, engine
from .routers import auth, career, challenges, coach, opportunities, profile, social


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.hosted and not settings.demo and len(settings.configured_secret) < 32:
        raise RuntimeError("Configure a strong SECRET_KEY before hosting SkillSync")
    if settings.hosted and not settings.demo and not settings.database_url.startswith("postgresql+psycopg://"):
        raise RuntimeError("A persistent PostgreSQL database is required for hosted personal workspaces")
    if settings.demo and settings.eval_mode != "simulated":
        raise RuntimeError("Sample mode requires simulated challenge evaluation")
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="SkillSync AI API", version="1.0.0", lifespan=lifespan)
social.configure(app)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://localhost:5173", "https://localhost", "null"],
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, profile.router, career.router, challenges.router, opportunities.router, coach.router, social.router):
    app.include_router(r, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "demo" if settings.demo else "workspace"}



@app.middleware("http")
async def response_policy(request: Request, call_next):
    path = request.url.path
    private_writes = {"/api/auth/login", "/api/auth/register", "/api/me", "/api/resume", "/api/evidence"}
    if settings.demo and request.method not in {"GET", "HEAD", "OPTIONS"} and (
        path.rstrip("/") in private_writes or (path.startswith("/api/challenges/") and path.rstrip("/").endswith("/submit"))
    ):
        response = JSONResponse({"detail": "This is a sample workspace. Personal data and uploads are disabled."}, 403)
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

if settings.frontend_dir.exists():  # serve the UI from the same origin so no CORS setup is needed
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
