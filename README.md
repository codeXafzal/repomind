# RepoMind · Chat with a GitHub codebase

Ask where a feature lives, inspect the evidence and get a guide to implementing a similar feature in your own project.

[Watch the 31-second walkthrough](docs/RepoMind-31s.mp4) · [Windows setup](docs/LOCAL.md) · [Publish your demo](docs/DEPLOY.md)

The video uses simulated responses to demonstrate the interface. Open frontend/public/demo.html in a browser for four prepared examples using RepoMind's own source. The guided demo works offline and does not call a model.

![RepoMind repository explorer](docs/ui-preview.png)

## Try it locally

From the project root follow the Windows setup guide and launch Start.cmd. Connect https://github.com/psf/requests using Connect repository. Try these questions in order.

1. Where is CaseInsensitiveDict defined?
2. How does the implementation preserve the original spelling of a header?
3. Show me how to implement a similar mapping with a small test.

Open a source link and compare the answer with the indexed commit. The index covers selected files. Missing results can reflect limited coverage.

## How it works

FastAPI downloads selected public files, splits code into chunks with line ranges and stores embeddings. Hybrid search combines text and vector rankings. Next.js displays streamed Markdown, a file explorer and source links. Local mode uses Ollama with Qwen and nomic-embed-text plus ChromaDB. Optional hosted mode uses Groq, Cohere and PostgreSQL with pgvector.

## Checks

Run python test_flow.py and python test_cloud.py separately from backend with both requirements files installed. These exercise simulated services. Run npm ci and npm run build from frontend. Verify provider access separately before sharing a live link.
