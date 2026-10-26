"""Runtime settings, read from environment variables (see .env.example)."""
import os
from pathlib import Path


class Settings:
    secret_key = os.getenv("SECRET_KEY", "dev-secret-change-me")
    database_url = os.getenv("DATABASE_URL", "sqlite:///./skillsync.db")
    token_minutes = int(os.getenv("TOKEN_MINUTES", "720"))
    github_token = os.getenv("GITHUB_TOKEN", "")  # optional: raises GitHub API rate limits
    # "github" inspects the submitted public repo; "simulated" is deterministic and works offline.
    eval_mode = os.getenv("EVAL_MODE", "github")
    frontend_dir = Path(os.getenv("FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend"))


settings = Settings()
