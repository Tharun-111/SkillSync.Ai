"""Short, evidence-grounded advice; model output never alters scores or records."""
import json
import os
import re

import httpx

TASKS = {
    "roadmap": "Write a practical seven-day study plan with daily goals and a way to verify progress.",
    "project": "Suggest one portfolio project, three milestones, and acceptance checks.",
    "interview": "Give three practice questions, key points to cover, and a self-scoring rubric.",
    "applications": "Give an application-readiness checklist and evidence to prepare. Never claim vacancies or apply.",
}
PROVIDERS = {
    "openai": ("OpenAI", "OPENAI_API_KEY", "OPENAI_MODEL"),
    "gemini": ("Google Gemini", "GEMINI_API_KEY", "GEMINI_MODEL"),
    "anthropic": ("Anthropic Claude", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"),
    "openrouter": ("OpenRouter (configured model)", "OPENROUTER_API_KEY", "OPENROUTER_MODEL"),
}
MODEL_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,159}\Z")
GEMINI_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}\Z")


def configured(provider):
    _, key_var, model_var = PROVIDERS[provider]
    key, model = os.getenv(key_var, "").strip(), os.getenv(model_var, "").strip()
    allowed = GEMINI_ID if provider == "gemini" else MODEL_ID
    return (key, model) if key and allowed.fullmatch(model) else None


def context_for(report):
    return {"role": report["role"], "readiness": report["ready"],
            "skills": [{"skill": r["n"], "level": r["cur"], "target": r["req"]}
                       for r in report["rows"][:10]]}


def local_plan(task, ctx):
    skills = ctx["skills"]
    focus = [r["skill"] for r in skills if r["level"] < r["target"]][:3]
    if not focus:
        focus = [r["skill"] for r in skills][:3]
    first = focus[0] if focus else "core skills"
    second = focus[1] if len(focus) > 1 else first
    title = f'{ctx["role"]} · {ctx["readiness"]}% evidence readiness\nFocus: {", ".join(focus)}'
    if task == "project":
        body = (f"Build a small {ctx['role']} portfolio project that uses {first}.\n"
                f"1. Pick one problem, write example inputs and outputs, and make a baseline using {first}.\n"
                f"2. Extend it with {second} and write tests for normal inputs and edge cases.\n"
                "3. Publish a README with setup, a sample result and one limitation.\n"
                "Done when a classmate can reproduce your result without your help.")
    elif task == "interview":
        body = (f"1. Explain {first} to a beginner and give a concrete example.\n"
                f"2. Walk through how you used or would use {second} to solve a project problem.\n"
                f"3. Describe how you would test and debug a result involving {first}.\n"
                "Score each answer 0–2 for accuracy, example and tradeoff; retry your lowest score.")
    elif task == "applications":
        body = (f"1. Find a live employer posting for {ctx['role']} and check batch, location and hours.\n"
                f"2. Add a truthful résumé bullet and a runnable project link showing {first} or {second}.\n"
                "3. Apply on the employer’s site yourself, then update your tracker after confirmation.\n"
                "Readiness measures your evidence; it is not a prediction of getting hired.")
    else:
        body = (f"Day 1: Review {first}; write a five-question self-check.\n"
                f"Day 2: Complete a small {first} exercise without a tutorial.\n"
                f"Day 3: Review {second}; explain one practical use.\n"
                "Day 4: Combine your exercises in a small project.\n"
                "Day 5: Add tests and record expected versus actual results.\n"
                "Day 6: Write a README and record one limitation.\n"
                "Day 7: Repeat your self-check, add new evidence and recheck the gaps.")
    return title + "\n\n" + body


def provider_plan(provider, config, task, context):
    key, model = config
    prompt = (TASKS[task] + " Use only this evidence summary. Give concise plain text, "
              "state what still needs proof, do not predict hiring outcomes or invent qualifications.\n"
              + json.dumps(context, ensure_ascii=True))
    headers = {}
    if provider == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers["x-goog-api-key"] = key
        payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": 900}}
    elif provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        payload = {"model": model, "max_tokens": 900, "messages": [{"role": "user", "content": prompt}]}
    else:
        url = ("https://api.openai.com/v1/chat/completions" if provider == "openai"
               else "https://openrouter.ai/api/v1/chat/completions")
        headers["Authorization"] = f"Bearer {key}"
        cap = "max_completion_tokens" if provider == "openai" else "max_tokens"
        payload = {"model": model, cap: 900, "messages": [{"role": "user", "content": prompt}]}
    with httpx.Client(timeout=httpx.Timeout(16, connect=5), follow_redirects=False) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        result = response.json()
    if provider == "gemini":
        output = " ".join(p.get("text", "") for p in result["candidates"][0]["content"]["parts"])
    elif provider == "anthropic":
        output = " ".join(p.get("text", "") for p in result["content"] if p.get("type") == "text")
    else:
        output = result["choices"][0]["message"]["content"]
    if not isinstance(output, str) or not output.strip():
        raise ValueError("Provider returned no text")
    return output.strip()[:6500]
