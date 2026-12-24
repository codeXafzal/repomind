"""Cloud-only adapters. Local use requires no cloud keys or database."""
import json
import os
import httpx
import psycopg
from fastapi import HTTPException

MODEL = os.getenv("GROQ_MODEL","openai/gpt-oss-20b")
for name in ("DATABASE_URL","GROQ_API_KEY","COHERE_API_KEY","FRONTEND_ORIGIN"):
    if not os.getenv(name):
        raise RuntimeError("Missing backend configuration: "+name)


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], sslmode="require",
                           connect_timeout=12, prepare_threshold=None)


def manifest(name):
    with connect() as db:
        row = db.execute("select info from repomind.projects where id=%s",(name,)).fetchone()
        return row[0] if row else None


def publish(name, info):
    with connect() as db:
        db.execute("insert into repomind.projects values(%s,%s::jsonb) on conflict(id) do update set info=excluded.info",
                   (name,json.dumps(info)))


class Store:
    def __init__(self, name):
        self.name=name

    def upsert(self,ids,embeddings,documents,metadatas):
        with connect() as db, db.cursor() as cur:
            cur.executemany("insert into repomind.chunks values (%s,%s,%s,%s::jsonb,%s::extensions.vector)",
                            [(self.name,i,d,json.dumps(m),json.dumps(e)) for i,e,d,m in zip(ids,embeddings,documents,metadatas,strict=True)])

    def get(self,include):
        with connect() as db:
            rows=db.execute("select id,content,meta from repomind.chunks where snapshot=%s",(self.name,)).fetchall()
        return dict(ids=[r[0] for r in rows],documents=[r[1] for r in rows],metadatas=[r[2] for r in rows])

    def query(self,query_embeddings,n_results,include):
        with connect() as db:
            rows=db.execute("""select id from repomind.chunks where snapshot=%s
                order by embedding operator(extensions.<=>) %s::extensions.vector limit %s""",
                (self.name,json.dumps(query_embeddings[0]),n_results)).fetchall()
        return {"ids":[[r[0] for r in rows]]}


class Database:
    def create_collection(self,name,**kwargs):
        return Store(name)
    get_collection=create_collection
    def delete_collection(self,name):
        with connect() as db:
            db.execute("delete from repomind.chunks where snapshot=%s",(name,))


def embed(texts):
    if not texts:
        return []
    kind="search_query" if texts[0].startswith("search_query: ") else "search_document"
    vectors=[]
    with httpx.Client(timeout=90) as client:
        for start in range(0,len(texts),32):
            batch=texts[start:start+32]
            res=client.post("https://api.cohere.com/v2/embed",
                headers={"Authorization":"Bearer "+os.environ["COHERE_API_KEY"]},
                json={"model":"embed-v4.0","input_type":kind,"embedding_types":["float"],
                      "output_dimension":1024,"texts":[t.removeprefix(kind+": ") for t in batch]})
            res.raise_for_status()
            values=res.json()["embeddings"]["float"]
            if len(values)!=len(batch) or any(len(v)!=1024 for v in values):
                raise HTTPException(502,"Unexpected embedding dimension or count.")
            vectors.extend(values)
    return vectors


def stream(payload):
    body=dict(model=MODEL,messages=payload["messages"],stream=True,
              max_completion_tokens=payload["options"]["num_predict"]+512,temperature=0.2)
    if MODEL.startswith("openai/gpt-oss"):
        body.update(reasoning_effort="low",reasoning_format="hidden")
    with httpx.stream("POST","https://api.groq.com/openai/v1/chat/completions",json=body,
                      headers={"Authorization":"Bearer "+os.environ["GROQ_API_KEY"]},timeout=120) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data:"):
                continue
            value=line[5:].strip()
            if value=="[DONE]":
                break
            event=json.loads(value)
            if event.get("error"):
                raise HTTPException(502,"Generation interrupted. Please retry.")
            for choice in event.get("choices",[]):
                yield {"message":{"content":choice.get("delta",{}).get("content") or ""},
                       "done":bool(choice.get("finish_reason")),"done_reason":choice.get("finish_reason")}
