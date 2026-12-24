"""Download a bounded snapshot of a public repository. Never extract or execute it."""
import io
import os
import re
import stat
import zipfile
from pathlib import PurePosixPath
from urllib.parse import quote
from functools import lru_cache

import httpx
from fastapi import HTTPException

MAX_ARCHIVE = 50 * 1024 * 1024
MAX_FILE = 250_000
MAX_FILES = 100
MAX_BYTES = 1_500_000
SKIP = set(".github .git .idea .vscode node_modules dist build .next __pycache__ venv .venv vendor docs docs_src tutorials tutorial samples tests test examples coverage target migrations __tests__ fixtures".split())
SOURCE = set(".py .js .jsx .ts .tsx .go .rs .java .cs .cpp .c .h .hpp .rb .php .swift .kt .vue .svelte .sql .html .css .sh .ipynb".split()) - {".ipynb"}
CONFIG = {"readme.md", "readme.rst", "readme", "pyproject.toml", "package.json", "requirements.txt", "cargo.toml", "go.mod", "pom.xml", "dockerfile", "compose.yaml", "docker-compose.yml"}
ENTRY = {"main.py", "app.py", "applications.py", "routing.py", "index.ts", "index.js", "page.tsx", "server.js", "main.go", "main.rs", "lib.rs", "urls.py", "routes.py"}


def priority(path):
    p = PurePosixPath(path.lower())
    return (0 if len(p.parts) == 1 and p.name in CONFIG else 1 if p.name in ENTRY else 2,
            p.suffix not in SOURCE, len(p.parts), str(p))


def eligible(path):
    p = PurePosixPath(path.lower())
    return (not SKIP.intersection(p.parts) and not any(part.startswith(".") for part in p.parts)
            and not p.name.endswith((".min.js", ".d.ts", ".min.css"))
            and (p.suffix in SOURCE or p.name in CONFIG))


def validate(owner, repo):
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,39}", owner) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", repo) or repo in {".", ".."}:
        raise HTTPException(400, "Invalid GitHub repository name.")


def github(owner, repo):
    validate(owner, repo)
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    return httpx.Client(base_url=f"https://api.github.com/repos/{owner}/{repo}/",
                        timeout=30, headers=headers, follow_redirects=False)


def read(client, path):
    response = client.get(path or str(client.base_url).rstrip("/"))
    if response.status_code == 404:
        raise HTTPException(404, "Public repository unavailable. Check owner and name.")
    if response.status_code in (403, 429):
        raise HTTPException(429, "GitHub denied access or reached its request limit.")
    if response.is_redirect:
        raise HTTPException(400, "Repository moved. Use its current GitHub URL.")
    response.raise_for_status()
    return response.json()


def get_repository(owner, repo):
    with github(owner, repo) as client:
        data = read(client, "")
    if data.get("private"):
        raise HTTPException(403, "Only public repositories are supported.")
    return {**{k: data[k] for k in ("name", "full_name", "description", "language", "default_branch")},
            "stars": data["stargazers_count"], "forks": data["forks_count"], "url": data["html_url"],
            "license": (data.get("license") or {}).get("spdx_id")}


def download_archive(owner, repo, commit):
    # The archive host is fixed, and no API token is sent to it.
    address = f"https://codeload.github.com/{owner}/{repo}/zip/{commit}"
    archive = io.BytesIO()
    with httpx.stream("GET", address, timeout=60, follow_redirects=False) as response:
        response.raise_for_status()
        for block in response.iter_bytes():
            if archive.tell() + len(block) > MAX_ARCHIVE:
                raise HTTPException(413, "Repository archive exceeds 50 MiB. Try a smaller repository.")
            archive.write(block)
    archive.seek(0)
    return archive


def select_files(archive):
    files, used = [], 0
    with zipfile.ZipFile(archive) as z:
        candidates = []
        directories = set()
        total = 0
        for item in z.infolist():
            parts = item.filename.split("/")[1:]
            if not parts or not parts[-1] or item.is_dir() or any(p in {"", ".", ".."} for p in parts):
                continue
            if stat.S_ISLNK(item.external_attr >> 16):
                continue
            path = "/".join(parts)
            total += 1
            if len(parts) > 1 and not SKIP.intersection(p.lower() for p in parts):
                directories.add(parts[0])
            if eligible(path) and 0 < item.file_size <= MAX_FILE:
                candidates.append((path, item))
        candidates.sort(key=lambda row: priority(row[0]))
        for path, item in candidates:
            if len(files) == MAX_FILES:
                break
            if used + item.file_size > MAX_BYTES:
                continue
            try:
                with z.open(item) as source:
                    raw = source.read(MAX_FILE + 1)
                if len(raw) > MAX_FILE:
                    continue
                content = raw.decode("utf-8")
            except (UnicodeDecodeError, RuntimeError, zipfile.BadZipFile):
                continue
            if content.strip() and "\x00" not in content:
                files.append(dict(path=path, size=len(raw), content=content))
                used += len(raw)
    return files, total, sorted(directories)[:30], len(candidates)


@lru_cache(maxsize=4)
def get_repository_files(owner, repo):
    info = get_repository(owner, repo)
    branch = info["default_branch"]
    with github(owner, repo) as client:
        commit = read(client, "commits/" + quote(branch, safe=""))["sha"]
    if not re.fullmatch(r"[0-9a-fA-F]{40}", commit):
        raise HTTPException(502, "Unexpected GitHub commit identifier.")
    try:
        files, total, directories, candidates = select_files(download_archive(owner, repo, commit))
    except zipfile.BadZipFile as exc:
        raise HTTPException(502, "GitHub returned an invalid archive.") from exc
    if not files:
        raise HTTPException(422, "No supported, nonempty source files found.")
    return dict(repository=info["full_name"], branch=branch, tree=commit, commit=commit, description=info["description"],
                language=info["language"], stars=info["stars"], license=info.get("license"), directories=directories,
                total_repo_files=total, eligible_files=candidates, total_files_fetched=len(files), files=files)
