# RepoMind V2.2 verification

## Passed in the development workspace

- Python backend unit/integration suite: 3 tests, all passed. Real ChromaDB, mock HTTP responses for public GitHub archives and Ollama. Covers versioned index, Python AST and overlapping chunks, file filtering, lexical plus semantic retrieval, commit citations, streamed response events, follow-up history, cache reuse, refresh, stale-commit handling, all three response profiles, profile-specific source count and output caps, model preload, Ollama timing metric conversion, automatic and explicit guide intent, target-stack propagation, exact selected source, setup context, license metadata, and missing-focus errors.
- Next.js optimized production build: compiled and TypeScript check passed.
- Chromium browser smoke test at 1440 × 900 and 390 × 844: passed. Connect URL, automatic overview, syntax-highlighted answer, source details/link, follow-up, reload persistence, separate chat, file filter, explain-file composer, response mode switching, preloading, performance details, mode persistence after reload, URL tracking parameter handling, implementation guide toggle and stack input, actual clipboard copy, source-to-guide selection and clear, mobile overflow check; no page errors in the test.
- UI preview images in this directory show fixture responses from tests. Their displayed timings are mock timings and do not represent real Ollama performance.

## Optional UI test on Windows

Use the backend virtual environment to install Playwright and its test browser. Stop any normal servers before running the mock test.

From the project root:

    .\backend\.venv\Scripts\python.exe -m pip install playwright
    .\backend\.venv\Scripts\python.exe -m playwright install chromium
    .\backend\.venv\Scripts\python.exe tests\mock_backend.py

In another terminal run the frontend (`npm.cmd ci`, `npm.cmd run build`, `npm.cmd start` from frontend). In a third terminal at the project root:

    .\backend\.venv\Scripts\python.exe tests\ui_smoke.py

This fixture uses a temporary index and does not connect to GitHub or Ollama. For real validation, stop mock backend and run Start.cmd against live Ollama. Windows launcher and local hardware inference have not been executed in the development workspace.

Guide content in the browser screenshot is a mocked fixture, not live AI output. Actual guidance relevance must be validated with Ollama and a real repository.
