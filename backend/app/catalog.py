"""Static reference data: roles, challenges, jobs, skill keywords.
Move these into database tables when you need an admin UI or live job feeds."""
import re

RQ = {"Beginner": 30, "Intermediate": 55, "Advanced": 80}  # required level -> proficiency %

ROLES = {
    "Machine Learning Engineer": {"d": "Design, train and ship ML models to production.",
        "r": {"Python": "Advanced", "Machine Learning": "Advanced", "SQL": "Intermediate",
              "Docker": "Advanced", "MLOps": "Intermediate", "FastAPI": "Intermediate"}},
    "Data Scientist": {"d": "Turn data into insight with statistics and modelling.",
        "r": {"Python": "Advanced", "Machine Learning": "Advanced", "SQL": "Advanced",
              "Statistics": "Advanced", "Git": "Intermediate"}},
    "Backend Developer": {"d": "Build reliable APIs and services.",
        "r": {"Python": "Advanced", "FastAPI": "Advanced", "SQL": "Advanced",
              "Docker": "Intermediate", "Git": "Intermediate"}},
    "Data Analyst": {"d": "Turn raw data into clear reports and business decisions.",
        "r": {"SQL": "Advanced", "Data Analysis": "Advanced", "Statistics": "Intermediate",
              "Python": "Intermediate", "Data Visualization": "Intermediate"}},
    "Full-Stack Developer": {"d": "Build accessible web interfaces and the APIs behind them.",
        "r": {"JavaScript": "Advanced", "React": "Intermediate", "FastAPI": "Intermediate",
              "SQL": "Intermediate", "Git": "Intermediate"}},
}

JOBS = [
    {"id": "analyst", "t": "Data Analyst Intern", "co": "Example Studio", "loc": "Hybrid · Chennai",
     "sk": ["SQL", "Data Analysis", "Data Visualization", "Statistics"]},
    {"id": "fullstack", "t": "Full-Stack Developer Intern", "co": "Example Works", "loc": "Remote",
     "sk": ["JavaScript", "React", "SQL", "Git"]},
    {"id": "mle", "t": "Machine Learning Engineer", "co": "Northwind AI", "loc": "Remote",
     "sk": ["Python", "Machine Learning", "SQL", "Docker", "MLOps"]},
    {"id": "jds", "t": "Junior Data Scientist", "co": "Lumen Analytics", "loc": "Bengaluru",
     "sk": ["Python", "SQL", "Statistics", "Machine Learning"]},
    {"id": "be", "t": "Backend Engineer (Python)", "co": "Stackwell", "loc": "Hybrid · Chennai",
     "sk": ["Python", "FastAPI", "SQL", "Docker", "Git"]},
    {"id": "mlops", "t": "MLOps Engineer I", "co": "Cloudline", "loc": "Remote",
     "sk": ["Python", "Docker", "MLOps", "Git"]},
]

SKILL_KEYWORDS = {
    "Data Analysis": r"data analy(?:sis|tics)|pandas|exploratory data analysis",
    "Data Visualization": r"data visuali[sz]ation|power bi|tableau|matplotlib|seaborn|plotly",
    "JavaScript": r"\bjavascript\b|\btypescript\b|node\.js",
    "React": r"\breact(?:js)?\b|next\.js",
    "Python": r"\bpython\b",
    "Machine Learning": r"machine learning|scikit-learn|sklearn|tensorflow|pytorch|xgboost|\bml\b",
    "SQL": r"\bsql\b|postgres|mysql|sqlite",
    "Docker": r"\bdocker\b|container",
    "MLOps": r"mlops|mlflow|kubeflow|model deployment|model registry",
    "FastAPI": r"fastapi",
    "Git": r"\bgit\b|github|gitlab",
    "Statistics": r"statistic|hypothesis test|regression analysis|probability",
}

CRIT = [["Correctness", 35], ["Code quality", 25], ["Architecture", 20], ["Documentation", 20]]


def chk(id, cat, w, label, kind, pat, tip, req=False, files=None):
    """A repository check. kind: path | content | readme. cat: correctness|quality|architecture|docs.
    `pat` is a regex or a callable(text)->bool. `req` marks checks that map to a stated requirement."""
    return dict(id=id, cat=cat, w=w, label=label, kind=kind, pat=pat, tip=tip, req=req, files=files)


_DOCS = [
    chk("readme", "docs", 3, "README present", "path", r"(^|/)readme(\.md|\.rst|\.txt)?$",
        "Add a README that explains setup and usage", True),
    chk("readme_depth", "docs", 3, "README documents several sections", "readme",
        lambda t: len(re.findall(r"(?m)^#{1,3} ", t)) >= 3 and len(t) >= 500,
        "Expand the README with setup, usage and design-decision sections"),
]
_QUALITY = [
    chk("tests", "quality", 3, "Automated tests included", "path",
        r"(^|/)(tests?/|test_[^/]*\.py$|[^/]*_test\.py$)", "Add automated tests for the core behaviour"),
    chk("ci", "quality", 2, "CI workflow configured", "path", r"^\.github/workflows/.+\.ya?ml$",
        "Add a GitHub Actions workflow that runs tests"),
]

CHALLENGES = [
    {"id": "ml-api", "t": "Build and Deploy an ML Prediction API", "d": "Intermediate", "h": "6–8 hrs",
     "sk": ["Python", "FastAPI", "Docker", "Machine Learning"],
     "obj": "Package a trained model behind a production-style REST API and ship it as a container image.",
     "req": ["Train a scikit-learn classifier on a public tabular dataset",
             "Expose POST /predict and GET /health with FastAPI and Pydantic validation",
             "Write a multi-stage Dockerfile that runs as a non-root user",
             "Add endpoint tests and a README with run instructions"],
     "out": ["Public GitHub repo with source, tests and Dockerfile",
             "A container that starts with one command and serves predictions",
             "README documenting the API, model metrics and design choices"],
     "why": "Builds FastAPI and Docker evidence for ML and backend roles.",
     "up": {"Docker": 30, "FastAPI": 25, "Machine Learning": 4, "Python": 2},
     "checks": [
        chk("docker", "correctness", 3, "Dockerfile present", "path", r"(^|/)dockerfile$", "Add a Dockerfile that builds and runs the API", True),
        chk("fastapi", "correctness", 3, "FastAPI service defined", "content", r"fastapi", "Use FastAPI to expose the model", True, r"(requirements[^/]*\.txt|pyproject\.toml|\.py)$"),
        chk("endpoints", "correctness", 4, "/predict and /health endpoints implemented", "content", lambda t: "/predict" in t and "/health" in t, "Expose POST /predict and GET /health", True, r"\.py$"),
        chk("train", "correctness", 2, "Training script or notebook included", "path", r"(train|model)[^/]*\.(py|ipynb)$", "Include a reproducible training script", True),
        chk("pydantic", "quality", 2, "Request validation with Pydantic", "content", r"basemodel", "Validate inputs with Pydantic models", False, r"\.py$"),
        chk("multistage", "architecture", 3, "Multi-stage Docker build", "content", lambda t: len(re.findall(r"(?im)^from\s", t)) >= 2, "Use a multi-stage Dockerfile to keep the image small", True, r"(^|/)dockerfile$"),
        chk("nonroot", "quality", 2, "Container runs as a non-root user", "content", r"(?im)^user\s+(?!root)", "Add a USER instruction so the container is not root", True, r"(^|/)dockerfile$"),
        chk("compose", "architecture", 2, "docker-compose file provided", "path", r"(^|/)docker-compose[^/]*\.ya?ml$", "Add a docker-compose file for one-command startup"),
        chk("layout", "architecture", 3, "Code split into modules", "path", r"(^|/)(app|src)/[^/]+\.py$", "Separate routes, schemas and model code into modules"),
        *_QUALITY, *_DOCS]},
    {"id": "mlflow", "t": "Track and Version Experiments with MLflow", "d": "Intermediate", "h": "4–5 hrs",
     "sk": ["Python", "MLOps", "Machine Learning"],
     "obj": "Make experiments reproducible with tracking, a model registry and a run comparison.",
     "req": ["Log parameters, metrics and artifacts for at least 5 runs",
             "Register the best model and promote it to staging",
             "Reload the registered model in a script and predict",
             "Document how to reproduce the best run"],
     "out": ["Repo with MLflow-instrumented training code", "Export of the run comparison", "Short reproducibility guide"],
     "why": "Builds MLOps evidence, a core requirement for ML platform roles.",
     "up": {"MLOps": 35, "Python": 1},
     "checks": [
        chk("mlflow", "correctness", 4, "MLflow used for tracking", "content", r"mlflow", "Instrument training with MLflow", True, r"(requirements[^/]*\.txt|pyproject\.toml|\.py)$"),
        chk("logging", "correctness", 3, "Parameters and metrics are logged", "content", r"log_(metric|param|params|metrics)", "Log parameters and metrics for every run", True, r"\.py$"),
        chk("registry", "correctness", 3, "Best model registered", "content", r"register_model|registered_model|model_registry|set_registered_model_alias|transition_model_version_stage", "Register the best model in the MLflow registry", True, r"\.py$"),
        chk("reload", "correctness", 2, "Registered model reloaded for prediction", "content", r"load_model|pyfunc", "Add a script that reloads the registered model", True, r"\.py$"),
        chk("seed", "quality", 2, "Randomness is seeded", "content", r"random_state|seed", "Seed random number generators so runs are reproducible", False, r"\.py$"),
        chk("deps", "architecture", 3, "Dependencies declared", "path", r"requirements[^/]*\.txt$|environment\.ya?ml$|pyproject\.toml$", "Declare dependencies in requirements.txt or pyproject.toml"),
        chk("layout", "architecture", 2, "Training code organised in modules", "path", r"(^|/)(src|app|training)/[^/]+\.py$", "Move training code into a package"),
        chk("repro", "docs", 3, "Reproduction steps documented", "readme", r"reproduc|re-run|rerun", "Document exactly how to reproduce the best run", True),
        *_QUALITY, *_DOCS]},
    {"id": "sql", "t": "Optimize Analytical SQL Queries", "d": "Intermediate", "h": "3 hrs",
     "sk": ["SQL", "Python"],
     "obj": "Rewrite slow analytical queries and prove the improvement with query plans.",
     "req": ["Load the provided retail dataset into PostgreSQL",
             "Rewrite 5 slow queries using CTEs, window functions and indexes",
             "Capture EXPLAIN ANALYZE before and after",
             "Summarise findings in a short report"],
     "out": ["SQL file with original and optimized queries", "Before/after execution plans", "One-page findings report"],
     "why": "Adds a graded, verifiable source of SQL evidence.",
     "up": {"SQL": 22, "Python": 1},
     "checks": [
        chk("sqlfiles", "correctness", 3, "SQL files included", "path", r"\.sql$", "Commit your queries as .sql files", True),
        chk("window", "correctness", 3, "Window functions used", "content", r"(?i)\bover\s*\(", "Use window functions where they simplify the query", True, r"\.sql$"),
        chk("cte", "correctness", 2, "CTEs used", "content", r"(?i)\bwith\s+\w+\s+as\s*\(", "Use CTEs to structure complex queries", True, r"\.sql$"),
        chk("index", "correctness", 3, "Indexes created", "content", r"(?i)create\s+(unique\s+)?index", "Add indexes that support the slow queries", True, r"\.sql$"),
        chk("explain", "correctness", 3, "Query plans captured", "content", r"(?i)explain", "Capture EXPLAIN ANALYZE output before and after", True, r"\.(sql|md|txt)$"),
        chk("beforeafter", "architecture", 3, "Original and optimized queries separated", "path", r"(before|after|original|optimi[sz]ed)", "Keep original and optimized versions side by side"),
        chk("schema", "architecture", 2, "Schema or data-loading script included", "path", r"(load|schema|seed|setup)[^/]*\.sql$|\.csv$", "Include a schema or load script so the work can be reproduced"),
        chk("comments", "quality", 3, "Queries are commented", "content", r"(?m)^\s*--", "Comment the intent of each query", False, r"\.sql$"),
        chk("report", "docs", 3, "Findings report included", "path", r"(report|findings|summary)[^/]*\.(md|pdf)$", "Add a short findings report", True),
        *_DOCS]},
]
