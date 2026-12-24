"""Compare warm local model generation using the same settings as RepoMind."""
import argparse
import json
import httpx
from fastapi import HTTPException
from app.services.embedding_service import OLLAMA
from app.services.model_service import warmup, model_payload, metrics

PROMPT = ("Explain how a REST API works in 100 words, including methods, "
          "request/response and JSON. Use plain English.")


def benchmark(profile):
    print(f"\n{profile.upper()}", flush=True)
    try:
        ready = warmup(profile)
        print("Preload:", ready, flush=True)
        result = httpx.post(OLLAMA + "/api/chat",
            json={**model_payload(profile), "stream": False,
                  "messages": [{"role": "user", "content": PROMPT}]},
            timeout=180, trust_env=False)
        result.raise_for_status()
        print(json.dumps(metrics(result.json()), indent=2), flush=True)
    except HTTPException as exc:
        print(exc.detail, flush=True)
    except (httpx.HTTPError, ValueError) as exc:
        print("Check Ollama, installed models and the console:", str(exc), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=["balanced", "fast", "detailed", "compare"], default="compare")
    args = parser.parse_args()
    for profile in (["balanced", "fast"] if args.profile == "compare" else [args.profile]):
        benchmark(profile)
