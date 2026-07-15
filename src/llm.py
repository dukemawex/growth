import json
import time
import requests
from . import config

OR_URL = "https://openrouter.ai/api/v1/chat/completions"


def _model(task):
    return {"reason": config.env("OR_MODEL_REASON"), "draft": config.env("OR_MODEL_DRAFT"), "fast": config.env("OR_MODEL_FAST")}[task]


def chat(task, messages, system=None, max_tokens=800, temperature=0.2, retries=3):
    api_key = config.env("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is required")
    msgs = ([{"role": "system", "content": system}] if system else []) + messages
    payload = {"model": _model(task), "messages": msgs, "max_tokens": max_tokens, "temperature": temperature}
    last = None
    for attempt in range(retries):
        try:
            r = requests.post(OR_URL, json=payload, timeout=45,
                              headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                                       "HTTP-Referer": "https://myrabbai.tus-e.com", "X-Title": "Growth Scout"})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e:  # noqa
            last = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"OpenRouter failed after {retries} tries: {last}")


def chat_json(task, messages, system=None, **kw):
    raw = chat(task, messages, system=system, **kw)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start:
        raw = raw[start:end + 1]
    return json.loads(raw)
