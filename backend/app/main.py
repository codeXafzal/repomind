import os, time, threading
from typing import Annotated

import httpx
from fastapi import FastAPI, Path
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict

from .services import rag_service
from .services.github_service import get_repository, get_repository_files
from .services.chunking_service import chunk_repository
from .services.embedding_service import embed_chunks
from .services.model_service import Profile, warmup
from .services.guide_service import Task

app = FastAPI(title="RepoMind", version="2.2.0")
Owner = Annotated[str, Path(pattern=r"^[a-zA-Z0-9-]{1,39}$")]
Repo = Annotated[str, Path(pattern=r"^[a-zA-Z0-9_.-]{1,100}$")]
ROOT = "/api/repository/{owner}/{repo}"


class Turn(BaseModel):
    question: str = Field(max_length=700)
    answer: str = Field(max_length=4000)


class SourceFocus(BaseModel):
    path: str = Field(min_length=1, max_length=512)
    line: int | None = Field(default=None, ge=1)


class Query(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=700)
    history: list[Turn] = Field(default_factory=list, max_length=2)
    commit: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{40}$")
    profile: Profile = "balanced"
    task: Task = "auto"
    target_stack: str = Field(default="", max_length=160)
    focus: SourceFocus | None = None


class WarmupRequest(BaseModel):
    profile: Profile = "balanced"


recent=[]
quota_lock=threading.Lock()

@app.middleware("http")
async def validate_path(request, call_next):
    if any(part in (".", "..") for part in request.url.path.split("/")):
        return JSONResponse({"detail": "Invalid project path"}, status_code=400)
    if rag_service.CLOUD and request.method != "OPTIONS" and request.url.path != "/health":
        parts=request.url.path.split("/")
        if len(parts)!=6 or parts[1:3]!=["api","repository"] or parts[5] not in ("index-stream","stream") or request.method!="POST":
            return JSONResponse({"detail":"Demo endpoint unavailable."},status_code=404)
        allowed=os.getenv("DEMO_REPOS","psf/requests,expressjs/express").lower().split(",")
        if "/".join(parts[3:5]).lower() not in allowed:
            return JSONResponse({"detail":"Choose a featured repository."},status_code=403)
        with quota_lock:
            now=time.monotonic()
            recent[:]=[v for v in recent if now-v<60]
            if len(recent)>=12:
                return JSONResponse({"detail":"Demo busy. Retry in a minute."},status_code=429)
            recent.append(now)
    return await call_next(request)


@app.exception_handler(httpx.HTTPError)
async def upstream_error(request, exc):
    detail = "GitHub request failed. Check connectivity and repository access."
    if exc.request.url.host == "127.0.0.1":
        detail = "Ollama request failed. Check that Ollama is running and both models are installed."
        if isinstance(exc, httpx.HTTPStatusError):
            detail += " " + exc.response.text[:220]
    return JSONResponse({"detail": detail}, status_code=502)


@app.get("/")
def home():
    return {"message": "Welcome to RepoMind"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get(ROOT)
def metadata(owner: Owner, repo: Repo):
    return get_repository(owner, repo)


@app.get(ROOT + "/files")
def files(owner: Owner, repo: Repo):
    return get_repository_files(owner, repo)


@app.get(ROOT + "/chunks")
def chunks(owner: Owner, repo: Repo):
    data = files(owner, repo)
    parts = chunk_repository(data["files"])
    return dict(repository=data["repository"], total_files=len(data["files"]),
                total_chunks=len(parts), sample_chunks=parts[:3])


@app.get(ROOT + "/embeddings")
def embeddings(owner: Owner, repo: Repo):
    data = files(owner, repo)
    parts = chunk_repository(data["files"])
    sample = embed_chunks(parts[:5])
    return dict(repository=data["repository"], total_chunks=len(parts), embedded_chunks=len(sample),
                embedding_dimension=len(sample[0]["embedding"]) if sample else 0,
                samples=[dict(path=c["path"], start_line=c["start_line"], end_line=c["end_line"],
                              embedding_preview=c["embedding"][:5]) for c in sample])


@app.post(ROOT + "/index")
def index(owner: Owner, repo: Repo, refresh: bool = False):
    return rag_service.index(owner, repo, refresh)


@app.post(ROOT + "/search")
def search(owner: Owner, repo: Repo, query: Query):
    return {"sources": rag_service.search(owner, repo, query.question)}


@app.post(ROOT + "/ask")
def ask(owner: Owner, repo: Repo, query: Query):
    return rag_service.ask(owner, repo, query.question, [h.model_dump() for h in query.history], query.commit, query.profile, query.task, query.target_stack, query.focus.model_dump() if query.focus else None)


def stream_response(events):
    import json
    from fastapi import HTTPException
    from fastapi.responses import StreamingResponse

    def lines():
        try:
            for event in events:
                yield json.dumps(event) + "\n"
        except HTTPException as exc:
            yield json.dumps(dict(error=exc.detail)) + "\n"
        except httpx.HTTPError:
            yield json.dumps(dict(error="Upstream request failed. Check GitHub or the configured model providers.")) + "\n"
        except Exception:
            import logging
            logging.error("RepoMind stream failed")
            yield json.dumps(dict(error="Operation failed. Check the backend terminal.")) + "\n"
    return StreamingResponse(lines(), media_type="application/x-ndjson", headers={"Cache-Control":"no-store"})


@app.post(ROOT + "/stream")
def stream(owner: Owner, repo: Repo, query: Query):
    return stream_response(rag_service.events(owner, repo, query.question, [h.model_dump() for h in query.history], query.commit, query.profile, query.task, query.target_stack, query.focus.model_dump() if query.focus else None))


@app.post(ROOT + "/index-stream")
def index_stream(owner: Owner, repo: Repo, refresh: bool = False):
    return stream_response(rag_service.index_events(owner, repo, refresh))


@app.get(ROOT + "/indexed")
def indexed(owner: Owner, repo: Repo):
    return rag_service.project(owner, repo)


@app.post("/api/model/warmup")
def preload_model(request: WarmupRequest):
    return warmup(request.profile)

app.add_middleware(CORSMiddleware, allow_origins=[os.environ["FRONTEND_ORIGIN"].rstrip("/")] if rag_service.CLOUD else ["http://localhost:3000", "http://127.0.0.1:3000"],
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
