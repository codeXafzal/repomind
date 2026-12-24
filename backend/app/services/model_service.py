"""Local generation profiles, preloading, and Ollama runtime metrics."""
from typing import Literal
import httpx
from fastapi import HTTPException
from .embedding_service import OLLAMA

Profile = Literal["balanced", "fast", "detailed"]
PROFILES = {
    "balanced": {"model": "qwen2.5-coder:3b", "label": "Balanced · Qwen 3B", "ctx": 6144, "predict": 192,
                 "sources": 3, "instruction": "Prefer a short direct answer, around 80 words unless code is necessary."},
    "fast": {"model": "qwen2.5-coder:1.5b", "label": "Fast · Qwen 1.5B", "ctx": 4096, "predict": 160,
             "sources": 2, "instruction": "Give a direct answer in 2–4 short sentences. Cite the source excerpts."},
    "detailed": {"model": "qwen2.5-coder:3b", "label": "Detailed · Qwen 3B", "ctx": 6144, "predict": 384,
                 "sources": 3, "instruction": "Explain the important implementation details with citations and examples where useful."},
}

KEEP_ALIVE = "30m"


def get_profile(profile: Profile):
    return PROFILES[profile]


def model_payload(profile: Profile):
    selected = get_profile(profile)
    return {"model": selected["model"], "keep_alive": KEEP_ALIVE,
            "options": {"temperature": 0.1, "num_ctx": selected["ctx"], "num_predict": selected["predict"]}}


def checked_response(response, profile: Profile):
    if response.status_code == 404:
        name = get_profile(profile)["model"]
        raise HTTPException(404, f"Model unavailable. Run ollama pull {name} in PowerShell, then retry.")
    response.raise_for_status()


def seconds(value):
    return round(value/1_000_000_000, 2) if isinstance(value, (int, float)) and value >= 0 else None


def metrics(result, retrieval=None):
    count = result.get("eval_count")
    duration = result.get("eval_duration")
    return {
        "load_s": seconds(result.get("load_duration")),
        "prompt_s": seconds(result.get("prompt_eval_duration")),
        "decode_s": seconds(duration),
        "tokens_per_second": round(count/(duration/1_000_000_000), 2) if isinstance(count, int) and isinstance(duration, (int, float)) and duration > 0 else None,
        "output_tokens": count,
        "retrieval_s": round(retrieval, 3) if retrieval is not None else None,
    }


def warmup(profile: Profile):
    response = httpx.post(OLLAMA + "/api/chat", json={**model_payload(profile), "messages": [], "stream": False},
                          timeout=180, trust_env=False)
    checked_response(response, profile)
    result = response.json()
    return {"model": get_profile(profile)["model"], "profile": profile, "load_s": seconds(result.get("load_duration"))}
