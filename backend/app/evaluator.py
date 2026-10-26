"""Rule-based challenge evaluator. Inspects a public GitHub repo against each challenge's checks.
Swap `evaluate` for an LLM-assisted reviewer later; keep the returned shape."""
import hashlib
import re

from .config import settings
from .github import fetch_repo

ORDER = ["quality", "correctness", "architecture", "docs"]  # matches UI: Code Quality, Correctness, Architecture, Documentation


def _test(pat, text):
    return bool(pat(text)) if callable(pat) else bool(re.search(pat, text, re.I))


def _run(repo, c):
    if c["kind"] == "path":
        return bool(repo.match(c["pat"]))
    text = repo.readme() if c["kind"] == "readme" else repo.text(c["files"])
    return bool(text) and _test(c["pat"], text)


def evaluate(challenge: dict, repo_url: str) -> dict:
    checks = challenge["checks"]
    if settings.eval_mode == "simulated":
        res = {c["id"]: int(hashlib.sha256((repo_url + c["id"]).encode()).hexdigest(), 16) % 10 < 8 for c in checks}
    else:
        repo = fetch_repo(repo_url)
        res = {c["id"]: _run(repo, c) for c in checks}

    def pct(cat):
        cs = [c for c in checks if c["cat"] == cat]
        tot = sum(c["w"] for c in cs)
        return round(100 * sum(c["w"] for c in cs if res[c["id"]]) / tot) if tot else 0

    m = [pct(k) for k in ORDER]
    overall = round(m[1] * .35 + m[0] * .25 + m[2] * .20 + m[3] * .20)
    passed = sorted((c for c in checks if res[c["id"]]), key=lambda c: -c["w"])
    failed = sorted((c for c in checks if not res[c["id"]]), key=lambda c: -c["w"])
    return {
        "o": overall, "m": m,
        "s": [c["label"] for c in passed][:4] or ["Repository is accessible and readable"],
        "w": [f'{c["label"]}: not found' for c in failed if not c["req"]][:4],
        "x": [c["label"] for c in failed if c["req"]][:5],
        "i": [c["tip"] for c in failed][:4],
    }
