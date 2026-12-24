"""Development-only backend for UI smoke tests. Never runs live GitHub or Ollama calls."""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import httpx
import uvicorn
from test_flow import app, mock_send

if __name__ == "__main__":
    with patch.object(httpx.HTTPTransport, "handle_request", mock_send):
        uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
