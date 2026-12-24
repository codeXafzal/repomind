# RepoMind V2.2

A local AI codebase explorer built with FastAPI, Next.js, ChromaDB and Ollama. Paste a public GitHub URL, index the code, receive a generated overview and ask follow-up questions. The assistant streams Markdown with citations to the indexed Git commit.

## Upgrade an existing V2 or V2.1 installation (keep your index and chats)

Stop both servers. Keep a backup of your existing project. Extract this ZIP and copy the contents of the RepoMind-V2.2 folder into the existing V2 folder, replacing matching source files. The archive contains no .repomind database or browser data, so existing V2 indexes and local chat history remain intact. The index schema and browser storage key are unchanged. Use the same http://127.0.0.1:3000 address when restarting. Do not delete backend/.repomind. You can also install to a separate directory, but that directory will have a new backend index.

Run Start.cmd as before. Balanced mode works with your existing 3B model. To unlock Fast mode, run:

    ollama pull qwen2.5-coder:1.5b

Choose a response mode in the chat composer, and optionally click Warm model before sending the first question. The connect screen also offers these controls. Warming preloads the selected model with the exact context settings used for answers; it may take several seconds. Actual model residency depends on Ollama and memory pressure.

| Mode | Model | Excerpts | Max output tokens |
|---|---|---:|---:|
| Fast | qwen2.5-coder:1.5b | 2 | 160 |
| Balanced (default) | qwen2.5-coder:3b | 3 | 192 |
| Detailed | qwen2.5-coder:3b | 3 | 384 |

Fast mode may lose accuracy on complex questions. Switch to Detailed for architecture and nuanced code explanations. The smaller model is optional. All modes share the same embedding index and local conversation data. Model replies use separate caches per mode.

Expand Performance below a generated answer to see retrieval time, Ollama model load, prompt evaluation, generation time, tokens generated and generation rate. Cached answers show browser timings only. Model generation speed depends on hardware, power settings, other workloads and answer length; no guaranteed acceleration.

Benchmark model generation after a warmup:

    cd backend
    .\.venv\Scripts\python.exe benchmark.py

The script attempts the existing 3B and optional 1.5B models with the same API context settings as the matching app modes. If a model is missing, install it only if desired. Use --profile balanced or --profile fast for individual runs. Do not run this benchmark while the app is generating.

## Build guides and reusable code

RepoMind recognizes practical questions such as "How can I use requests.get in my own FastAPI project?" and "What useful features from this repo can I implement?". It generates integration guidance using the indexed source and repository metadata.

- Click **Build guide** in the composer to explicitly request implementation steps. Enter your target stack (for example, Next.js + Python FastAPI), then ask what you want to build. The target stack is optional.
- The guide uses Qwen Coder 3B automatically, with a larger output budget (640 tokens) for setup commands, steps, a proposed code example and a verification step. Fast mode remains available for ordinary questions. Guides can take longer to generate.
- Expand a cited source and click **Use in project** to focus the next question on the exact indexed file and line. Click **Build with this** below an answer to prepare a follow-up guide.
- Use **Copy code** in any fenced code block (including cited excerpts). The copied text contains code, without Markdown fences or syntax-highlight markup. Always inspect commands and examples before executing them.
- Generated examples are suggestions and are not executed or automatically merged into your project. Repository claims are grounded in source excerpts; target-project code is an adaptation. Check the source license and attribution requirements before copying existing code. The repository panel and guides link to the indexed commit; newly built indexes include GitHub's reported license identifier when available. Older indexes still work and show a license check link.
- Paste public repository URLs with tracking query parameters normally in the Connect repository screen; RepoMind strips the extra parameters.

Try these questions:

    What features from this library could be useful in a FastAPI backend?
    How can I integrate requests.get() into my own Python app? Show setup and example.
    How can I adapt this selected component for my Next.js application?

## Windows quick start

1. Extract RepoMind-V2.2.zip into a NEW folder, for example D:\RepoMind-V2.2. Keep your old RepoMind folder as a backup.
2. Stop the old frontend/backend with Ctrl+C. Ports 3000 and 8000 must be free.
3. Make sure Python 3.11 or 3.12 (Windows py launcher), Node 22 or 24, npm and Ollama are installed.
4. Open Ollama and verify `ollama list` shows `nomic-embed-text` and `qwen2.5-coder:3b`. If missing, run `ollama pull nomic-embed-text` and `ollama pull qwen2.5-coder:3b`.
5. Double-click Start.cmd in the extracted folder. Keep both terminal windows open.
6. Visit http://127.0.0.1:3000.

For manual startup use two PowerShell terminals from the extracted project directory.

Backend:

    Set-Location backend
    py -3.11 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe test_flow.py
    .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

Substitute -3.12 if needed. Frontend:

    Set-Location frontend
    npm.cmd ci
    npm.cmd run dev

Or run `npm.cmd run build` followed by `npm.cmd start` for a production build. API documentation is at http://127.0.0.1:8000/docs.

## How to use

- Paste a public GitHub URL, such as https://github.com/fastapi/fastapi.
- Watch the indexing progress. A generated repository overview appears after indexing.
- Ask "Where is the FastAPI class defined?" or "How does routing work?" and then "Explain that function".
- The right pane has indexed files. Filter files, click a file to prefill an explanation question, or open the original file on GitHub.
- Expand source references for matching line ranges. The links refer to the indexed commit.
- The left pane has conversations saved in the browser. New chat starts a separate conversation. Connect repository uses a new or saved index. Refresh from GitHub creates a fresh index and conversation. If the indexed commit changes, older chats remain visible but cannot send questions against the changed index.
- Stop generation if needed. Reloading while an operation is running may lose the unsaved partial answer. Clearing browser storage clears local chat history.

## How the pipeline works

1. GitHub metadata + latest default-branch commit. Download the commit ZIP in memory and read selected text without extraction or execution.
2. Prioritize README, manifests and source files. Filter tutorial, generated, dependency and test folders. Python AST locates definitions and methods, with overlapping line windows for long definitions and other languages.
3. Embed up to 900 chunks using nomic-embed-text; store vectors and line metadata in ChromaDB.
4. Use BM25 lexical rank and vector search, fused using reciprocal rank. Broad overview queries include the README where available. Follow-ups add the previous question to retrieval and the last two turns to the prompt.
5. Prompt Qwen using metadata and three retrieved excerpts. Stream answer fragments as newline-delimited JSON through FastAPI. Render Markdown and syntax-highlighted code in Next.js.

## Speed and scope

First indexing can take minutes depending on the repository and hardware. A snapshot is limited to 50 MiB compressed, 100 selected files, 250 KB per file, 1.5 MB selected source and 900 chunks. The index is a prioritized sample, not every file in a large repository. The explorer reports indexed files and repository count. Large archives need a smaller repository or increased resource limits.

Already indexed repositories reuse the persistent index without network requests until manually refreshed. Embedding requests use a 15-minute keep-alive and chat requests use a 30-minute keep-alive; Ollama may still unload models when RAM/VRAM is tight. Replies stream immediately and have an output cap determined by the selected mode. Completed answers are cached in memory for matching index/question/context. A repeated question with different history uses a fresh generation. The UI reports time to first visible text and total response time. No specific GPU speed is guaranteed.

To diagnose speed during a generation, use `ollama ps` and `nvidia-smi`. Cold starts and GPU/CPU offloading can increase wait time. New chat messages include the two previous completed turns rather than the whole conversation. References are retrieved excerpts; check claims against the linked source.

## Data and troubleshooting

- Only loopback listeners, no authentication; designed for a single local user. Do not expose these ports publicly.
- Public code is treated as untrusted text; repository code is never executed. Do not enter private information. Outbound requests go to GitHub for public repository snapshots and local Ollama for AI.
- GitHub request limits: wait or set an optional read-only GITHUB_TOKEN in the backend environment. Never place it in frontend files or commit it.
- Persistent vector data lives in backend/.repomind. Refresh can leave old collections on disk; to reset, stop the backend and move this folder aside. Previous V1 indexes are rebuilt automatically.
- The backend uses bounded timeouts. Check the terminal and `ollama list` on failure. Reconnect if you see an index error after resetting the database.
- Model response can be inaccurate or omit relevant files. Metadata, citations and file scope make the limitations visible.

## Tests

`python test_flow.py` in backend uses real ChromaDB and simulated GitHub archives and Ollama streams. It verifies filtering, Python definition line ranges, embedding/index persistence, hybrid retrieval, citations, overview, follow-up context, caching and streaming. Frontend `npm.cmd run build` checks compilation and TypeScript. Real inference speed and Windows launcher require testing on your own laptop.

Core files: backend/app/services (GitHub snapshot, chunking, embeddings, retrieval and generation), backend/app/main.py (API), frontend/src/app/page.tsx (chat UI), frontend/src/app/style.css (dark responsive styling).
