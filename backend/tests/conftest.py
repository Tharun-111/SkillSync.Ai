import os

os.environ["DATABASE_URL"] = "sqlite:///./test_skillsync.db"
os.environ["EVAL_MODE"] = "simulated"  # no network in tests
os.environ["SECRET_KEY"] = "unit-tests-only-not-for-deployment-2026"
