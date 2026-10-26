import os

os.environ["DATABASE_URL"] = "sqlite:///./test_skillsync.db"
os.environ["EVAL_MODE"] = "simulated"  # no network in tests
