from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import models  # noqa: F401  (registers tables)
from .config import settings
from .database import Base, engine
from .routers import auth, career, challenges, opportunities, profile


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="SkillSync AI API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://localhost:5173", "https://localhost", "null"],
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, profile.router, career.router, challenges.router, opportunities.router):
    app.include_router(r, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok"}


if settings.frontend_dir.exists():  # serve the UI from the same origin so no CORS setup is needed
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
