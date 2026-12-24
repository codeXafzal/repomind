import os
import httpx
from fastapi import HTTPException

OLLAMA = "http://127.0.0.1:11434"


def generate_embeddings(texts):
    vectors = []
    with httpx.Client(timeout=180, trust_env=False) as client:
        for start in range(0, len(texts), 8):
            batch = texts[start:start+8]
            response = client.post(OLLAMA + "/api/embed", json={
                "model": "nomic-embed-text", "input": batch, "truncate": False, "keep_alive": "15m"})
            response.raise_for_status()
            values = response.json()["embeddings"]
            if len(values) != len(batch):
                raise HTTPException(502, "Ollama returned an unexpected vector count.")
            vectors.extend(values)
    return vectors


def embed_chunks(chunks):
    vectors = generate_embeddings([
        f"search_document: File: {c['path']} Symbol: {c.get('symbol', '')}\n{c['content']}" for c in chunks])
    return [dict(c, embedding=v) for c, v in zip(chunks, vectors)]
