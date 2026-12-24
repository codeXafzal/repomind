"""Offline smoke test. Run separately from test_flow.py."""
import os
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient

if __name__ == "__main__":
    os.environ.update(REPOMIND_MODE="cloud", FRONTEND_ORIGIN="https://example.org",
                      DATABASE_URL="mock", COHERE_API_KEY="mock", GROQ_API_KEY="mock")
    from app.main import app
    from app.services import cloud
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/api/repository/other/repo/stream").status_code == 403
        assert client.post("/api/repository/psf/requests/stream",json={}).status_code == 422
    def respond(self,request):
        if request.url.host=="api.cohere.com":
            return httpx.Response(200,json={"embeddings":{"float":[[0.01]*1024]}})
        return httpx.Response(200,content=b'data: {"choices":[{"delta":{"content":"Hi"}}]}\n\ndata: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n')
    with patch.object(httpx.HTTPTransport,"handle_request",respond):
        assert len(cloud.embed(["search_query: test"])[0])==1024
        out=list(cloud.stream(dict(messages=[],options=dict(num_predict=80))))
        assert out[0]["message"]["content"]=="Hi" and out[-1]["done"]
    print("Cloud offline checks passed")
