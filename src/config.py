import os
import yaml

DEFAULTS = {
    "OR_MODEL_REASON": "openai/gpt-5.6-terra",
    "OR_MODEL_DRAFT": "openai/gpt-5.6-luna",
    "OR_MODEL_FAST": "openai/gpt-5.6-sol",
    "SEND_ENABLED": "0",
    "AUTO_FOLLOWUP_MIN": "85",
    "MIN_SURFACE": "60",
}


def env(key, default=None):
    return os.environ.get(key, DEFAULTS.get(key, default))


def env_int(key):
    return int(env(key))


def send_enabled():
    return env("SEND_ENABLED") in ("1", "true", "True", "yes")


def load_config(path="config.yaml"):
    with open(path, "r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    s = cfg.get("startup", {})
    missing = [k for k in ("name", "icp", "sender", "recipients") if not s.get(k)]
    if missing:
        raise ValueError(f"config.yaml missing required startup fields: {missing}")
    if not s["recipients"]:
        raise ValueError("config.yaml: at least one recipient required")
    return cfg
