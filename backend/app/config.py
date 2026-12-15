"""Runtime settings, read from environment variables (see .env.example)."""
import os
import secrets
from pathlib import Path


class Settings:
    demo = os.getenv("SKILLSYNC_DEMO") == "1"
    hosted = os.getenv("RENDER") == "true" or os.getenv("SKILLSYNC_HOSTED") == "1"
    configured_secret = os.getenv("SECRET_KEY", "")
    secret_key = configured_secret or secrets.token_urlsafe(48)
    database_url = os.getenv("DATABASE_URL", "sqlite:///./skillsync.db")
    token_minutes = int(os.getenv("TOKEN_MINUTES", "720"))
    github_token = os.getenv("GITHUB_TOKEN", "")  # optional: raises GitHub API rate limits
    # "github" inspects the submitted public repo; "simulated" is deterministic and works offline.
    eval_mode = os.getenv("EVAL_MODE", "github")
    frontend_dir = Path(os.getenv("FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend"))


settings = Settings()
