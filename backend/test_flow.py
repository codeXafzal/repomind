"""Backend tests using real ChromaDB with simulated GitHub and Ollama HTTP services."""
import io
import json
import os
import tempfile
import unittest
import zipfile
from unittest.mock import patch
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"
temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["REPOMIND_DATA"] = temp.name
from app.main import app
from app.services.chunking_service import chunk_file, code_chunks
from app.services import rag_service, github_service

SHA = "a" * 40
requests = []
FILES = {
    "README.md": "# Demo shop\nA Python sample illustrating checkout and greetings.\n",
    "main.py": 'def greet(name):\n    return "Welcome " + name\n',
    "cart.py": "def total(cart):\n    return sum(cart)\n",
    "docs_src/main.py": "def irrelevant(): pass",
    ".github/form.py": "def form(): pass",
    "requirements.txt": "fastapi\n",
}

def archive():
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for path, text in FILES.items():
            z.writestr("repo-"+SHA+"/"+path,text)
    return data.getvalue()


def mock_send(self, req):
    path = req.url.path
    requests.append((path, req.content))
    if path == "/repos/demo/sample":
        data = dict(name="sample", full_name="demo/sample", description="Demo shop", language="Python",
                    default_branch="master", stargazers_count=5, forks_count=0, html_url="https://github.com/demo/sample",license={"spdx_id":"MIT"})
    elif path.endswith("/commits/master"):
        data = dict(sha=SHA)
    elif path == "/demo/sample/zip/"+SHA:
        return httpx.Response(200, content=archive(), request=req)
    elif path == "/api/embed":
        # Deliberately misleading semantic match: keyword score must rescue greet.
        data = dict(embeddings=[[0.,1.] if "search_document:" in t and "greet" in t else [1.,0.] for t in json.loads(req.content)["input"]])
    elif path == "/api/chat":
        body = json.loads(req.content)
        if not body["messages"]:
            assert not body["stream"]
            return httpx.Response(200, json={"done":True,"load_duration":8000000000}, request=req)
        assert body["stream"]
        assert "Demo shop" in body["messages"][1]["content"]
        if "practical integration guide" in body["messages"][0]["content"]:
            text = ("## What to use\nUse the indexed function [1].\n\n## Steps\n1. Create a helper.\n2. Call it in your app.\n\n"
                    "## Example\n```python\nprint('Hello')\n```\n\n## Test\nRun the example.")
            return httpx.Response(200, content=(json.dumps({"message":{"content":text},"done":True,"eval_count":50,"eval_duration":5000000000})+"\n").encode(), request=req)
        return httpx.Response(200, content=(
            json.dumps({"message":{"content":"The demo shop is a Python project. See "}})+"\n"+
            json.dumps({"message":{"content":"`greet` [1].\n\n```python\nprint('Welcome')\n```"},"done":True,"eval_count":20, "eval_duration":5000000000, "load_duration":200000000, "prompt_eval_duration":100000000})+"\n").encode(), request=req)
    else:
        raise AssertionError(str(req.url))
    return httpx.Response(200, json=data, request=req)


class Flow(unittest.TestCase):
    def test_chunking(self):
        parts = chunk_file("a.md", "x\n"*158)
        self.assertEqual([(c["start_line"], c["end_line"]) for c in parts], [(1,60),(51,110),(101,158)])
        self.assertEqual(len(chunk_file("b.py", "x"*6100)),3)
        text = "import os\n\nclass A:\n    @staticmethod\n    def method():\n        return 1\n\ndef other():\n    return 2\n"
        chunks=code_chunks("demo.py",text)
        self.assertTrue(any(c["symbol"]=="A.method" and c["start_line"]==4 and c["end_line"]==6 for c in chunks))
        self.assertTrue(any(c["symbol"]=="other" for c in chunks))
        self.assertTrue(all(c["content"] in "\n".join(text.splitlines()[c["start_line"]-1:c["end_line"]]) for c in chunks))

    def test_archive(self):
        files,total,dirs,eligible=github_service.select_files(io.BytesIO(archive()))
        self.assertEqual(total,6)
        self.assertEqual(eligible,4)
        self.assertEqual(files[0]["path"],"README.md")
        self.assertFalse(any(f["path"].startswith(("docs_src",".github")) for f in files))

    @patch.object(httpx.HTTPTransport, "handle_request", mock_send)
    def test_pipeline(self):
        client = TestClient(app)
        root = "/api/repository/demo/sample"
        query = {"question":"Where is greet?"}
        self.assertEqual(client.post(root+"/ask", json=query).status_code,409)
        self.assertEqual(client.get(root).json()["default_branch"],"master")
        self.assertEqual(client.get(root+"/files").json()["total_files_fetched"],4)
        self.assertEqual(client.get(root+"/chunks").json()["total_chunks"],4)
        self.assertEqual(client.get(root+"/embeddings").json()["embedded_chunks"],4)
        rows = [json.loads(line) for line in client.post(root+"/index-stream").iter_lines()]
        self.assertEqual(rows[-1]["project"]["total_files"],4)
        self.assertTrue(any("completed" in r for r in rows))
        self.assertEqual(rows[-1]["project"]["license"],"MIT")
        old=rows[-1]["project"]
        n=len(requests)
        self.assertEqual(client.post(root+"/index").json(),old)
        self.assertEqual(len(requests),n)
        result = client.post(root+"/search",json=query).json()
        self.assertIn("main.py",[s["path"] for s in result["sources"]])
        self.assertIn(SHA,result["sources"][0]["url"])
        self.assertIn("main.py",[rag_service.lexical_index(old["collection"])[0][i][2]["path"] for i in rag_service.lexical_rank(old["collection"],"greet")])
        rows = [json.loads(line) for line in client.post(root+"/stream",json=query).iter_lines()]
        self.assertEqual(len([r for r in rows if "text" in r]),2)
        self.assertTrue(rows[-1]["done"])
        self.assertEqual(rows[-1]["metrics"]["tokens_per_second"],4.0)
        self.assertEqual(rows[-1]["metrics"]["load_s"],0.2)
        self.assertIn("Saved answer",client.post(root+"/stream",json=query).text)
        overview=client.post(root+"/stream",json={"question":"Give me an overview of this repository"}).text
        self.assertIn("README.md",overview)
        self.assertIn("Balanced",overview)
        follow=client.post(root+"/ask",json={"question":"How does it work?", "history":[{"question":"Where is greet?","answer":"It is in main.py"}]})
        self.assertEqual(follow.status_code,200)
        self.assertIn("older Git commit",client.post(root+"/stream",json={"question":"Explain", "commit":"b"*40}).text)
        chat_inputs=[json.loads(body) for path,body in requests if path=="/api/chat"]
        self.assertIn("It is in main.py",chat_inputs[-1]["messages"][1]["content"])
        self.assertEqual(client.post(root+"/ask",json={"question":" "}).status_code,422)
        for profile, model, ctx, predict, n_sources in (
                ("fast","qwen2.5-coder:1.5b",4096,160,2),
                ("balanced","qwen2.5-coder:3b",6144,192,3),
                ("detailed","qwen2.5-coder:3b",6144,384,3)):
            result = client.post(root+"/stream",json={"question":"Explain checkout","profile":profile})
            events = [json.loads(row) for row in result.iter_lines()]
            self.assertEqual(len(next(e["sources"] for e in events if "sources" in e)),n_sources)
            payload=json.loads([body for path,body in requests if path=="/api/chat"][-1])
            self.assertEqual(payload["model"],model)
            self.assertEqual(payload["options"]["num_ctx"],ctx)
            self.assertEqual(payload["options"]["num_predict"],predict)
            self.assertEqual(payload["keep_alive"],"30m")
            warm=client.post("/api/model/warmup",json={"profile":profile}).json()
            self.assertEqual(warm["model"],model)
            self.assertEqual(warm["load_s"],8.0)
        self.assertEqual(client.post(root+"/stream",json={"question":"Hi","profile":"unknown"}).status_code,422)
        automatic=client.post(root+"/ask",json={"question":"How can I use greet in my own project?"}).json()
        self.assertTrue(automatic["guide"])
        self.assertIn("## Steps",automatic["answer"])
        body={"question":"Explain a feature", "profile":"fast", "task":"guide", "target_stack":"FastAPI + Next.js",
              "focus":{"path":"cart.py", "line":1}}
        guide=client.post(root+"/ask",json=body).json()
        self.assertTrue(guide["guide"])
        self.assertEqual(guide["sources"][0]["path"],"cart.py")
        self.assertIn("## Example",guide["answer"])
        guide_payload=json.loads([data for path,data in requests if path=="/api/chat"][-1])
        self.assertEqual(guide_payload["model"],"qwen2.5-coder:3b")
        self.assertEqual(guide_payload["options"]["num_predict"],640)
        self.assertIn("FastAPI + Next.js",guide_payload["messages"][1]["content"])
        self.assertIn("license",guide_payload["messages"][0]["content"])
        self.assertFalse(client.post(root+"/ask",json={"question":"How can I reuse this?", "task":"explain"}).json()["guide"])
        self.assertIn("not in the active index",client.post(root+"/stream",json={"question":"Guide","task":"guide","focus":{"path":"missing.py"}}).text)
        refreshed=client.post(root+"/index?refresh=true").json()
        self.assertNotEqual(refreshed["collection"],old["collection"])
        self.assertEqual(client.get(root+"/indexed").json(),refreshed)


if __name__ == "__main__":
    unittest.main()
