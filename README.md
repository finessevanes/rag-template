# RAG Quickstart (0 → Hero in ~30 minutes)

Open-book answering over your own docs. You’ll:

- Add a few docs
- Build a tiny vector index (FAISS)
- Ask questions with citations

## 1. Repo layout (create folders only)

```bash
mkdir -p apps/api \
         apps/web \
         data/raw \
         data/processed \
         eval \
         infra/neo4j \
         infra/sql \
         scripts
```

### What these are for

- apps/api: (later) FastAPI service /ask
- apps/web: (later) small UI panel
- data/raw: your source docs (txt/md/pdf you’ll convert)
- data/processed: chunks/embeddings (generated)
- eval: (later) test Q/A
- infra/*: (later) pgvector/neo4j stuff
- scripts: helper scripts

For the first hero, we’ll only use data/raw and one Python file you’ll create at the repo root.

## 2. Prerequisites

Python 3.11+

An OpenAI API key (or switch the model later)

## 3. Put 2–10 documents in place

Add a few `.txt` or `.md` files you care about:
```bash
cp /path/to/notes.md data/raw/
# add more .txt/.md files as you like
```
// PDFs work too, but to stay fast we’ll start with txt/md.

## 4. Create a virtual env & install minimal deps
```
python -m venv .venv
# mac/linux:
source .venv/bin/activate
# windows powershell:
# .\.venv\Scripts\Activate.ps1

pip install openai faiss-cpu tiktoken
```
Set your key for this shell:
```bash
# mac/linux:
export OPENAI_API_KEY=sk-...
# windows powershell:
# $env:OPENAI_API_KEY="sk-..."
```

## 5. Create the minimal RAG script (one file)
Create a file named 'rag_simple.py' at the repo root and paste this:

```python
import os, time, glob, json
from pathlib import Path

# --- CONFIG ---
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
MODEL_EMB = "text-embedding-3-small"
MODEL_CHAT = "gpt-4o-mini"
DOCS_DIR = "data/raw"
INDEX_PATH = "faiss.index"
STORE_PATH = "data/processed/chunks.jsonl"

from openai import OpenAI
client = OpenAI(api_key=OPENAI_API_KEY)

def load_docs(folder):
    texts = []
    for path in glob.glob(f"{folder}/**/*", recursive=True):
        if any(path.endswith(ext) for ext in [".txt",".md",".mdx"]):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                texts.append((path, f.read()))
    return texts

def chunk_text(text, chunk_chars=3000, overlap_chars=600):
    chunks, i = [], 0
    step = max(1, chunk_chars - overlap_chars)
    while i < len(text):
        chunks.append(text[i:i+chunk_chars])
        i += step
    return chunks

def build_store():
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    entries = []
    for path, txt in load_docs(DOCS_DIR):
        for i, ch in enumerate(chunk_text(txt)):
            entries.append({"id": f"{path}:::{i}", "source": path, "text": ch})
    with open(STORE_PATH, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")
    print(f"Saved {len(entries)} chunks → {STORE_PATH}")
    return entries

def load_entries():
    entries = []
    with open(STORE_PATH, "r", encoding="utf-8") as f:
        for line in f:
            entries.append(json.loads(line))
    return entries

import numpy as np, faiss

def embed_texts(batch):
    resp = client.embeddings.create(model=MODEL_EMB, input=batch)
    return [np.array(d.embedding, dtype="float32") for d in resp.data]

def build_index(entries):
    vecs = []
    for i in range(0, len(entries), 64):
        batch = [e["text"] for e in entries[i:i+64]]
        vecs.extend(embed_texts(batch))
    mat = np.vstack(vecs)
    faiss.normalize_L2(mat)
    idx = faiss.IndexFlatIP(mat.shape[1])
    idx.add(mat)
    faiss.write_index(idx, INDEX_PATH)
    print(f"Wrote index with {idx.ntotal} vectors → {INDEX_PATH}")
    return idx

def ensure_ready():
    if not Path(STORE_PATH).exists():
        entries = build_store()
    else:
        entries = load_entries()
    if not Path(INDEX_PATH).exists():
        idx = build_index(entries)
    else:
        idx = faiss.read_index(INDEX_PATH)
    return entries, idx

def search(query, entries, idx, k=3):
    qv = embed_texts([query])[0].reshape(1, -1)
    faiss.normalize_L2(qv)
    D, I = idx.search(qv, k)
    hits = []
    for j, score in zip(I[0], D[0]):
        e = entries[j]
        hits.append({"text": e["text"], "source": e["source"], "score": float(score)})
    return hits

def ask(question, hits):
    context = "\n\n---\n\n".join(
        [f"[{i+1}] Source: {h['source']}\n{h['text']}" for i,h in enumerate(hits)]
    )
    prompt = f"""You are a careful assistant. Answer ONLY using the context below.
If context is not enough, say what is missing.

Question: {question}

Context:
{context}

Return:
- 3–6 sentence answer
- "Citations:" listing [1], [2], [3] used
"""
    t0 = time.time()
    resp = client.chat.completions.create(
        model=MODEL_CHAT,
        messages=[{"role":"user","content":prompt}]
    )
    latency_ms = int((time.time()-t0)*1000)
    return resp.choices[0].message.content, latency_ms

if __name__ == "__main__":
    assert OPENAI_API_KEY, "Set OPENAI_API_KEY env var."
    entries, idx = ensure_ready()
    print("Ready. Type a question (or 'exit'):\n")
    while True:
        q = input("> ").strip()
        if not q or q.lower() == "exit":
            break
        hits = search(q, entries, idx, k=3)
        if not hits:
            print("No relevant context found. Try simpler wording.")
            continue
        answer, ms = ask(q, hits)
        print(f"\n{answer}\n(latency: {ms} ms)\n")

```

## 6. Run it (your first "hero")

```bash
python rag_simple.py
# example:
# > what do my notes say about onboarding?
```
You’ll see a concise answer + Citations referring to the matching chunks/sources.

## 7. What's next (fast upgrades)
- Add PDFs: convert to text first (e.g., pypdf or unstructured) and drop into data/raw.
- Make it an API (later): create apps/api/main.py with FastAPI exposing /ask.
- Web panel (later): small textarea in apps/web that calls /ask and shows answer + citations.
- GraphRAG (later): build a tiny Neo4j graph from entities/relations if your questions are about relationships (policies, dependencies).

## 8. Common gotchas
- Empty answers? Add more/cleaner .md/.txt to data/raw.
- Messy output? Ask simpler, factual questions first.
- Slow? Fewer/lighter docs; smaller k (we use 3).

## 9. FAQ

Q: Can we swap models/vector DB later?
Yes. FAISS is the fastest "no-ops" start. You can move to pgvector/Pinecone later without changing the idea.

Q: Do we need GraphRAG now?
No. Only add it when relationships (who owns what, what depends on what, timelines) matter.

Q: Where to go to keep building?
- [Phase 2: GraphRAG (entity/relationship retrievel)](./GraphRAG.md)

## 10. Running Tests

If you've implemented Phase 3 (Data Pipeline), you can run the unit tests:

### Setup for Testing
First, ensure the package structure is set up correctly:
```bash
# Create __init__.py files (required for Python imports)
touch scripts/__init__.py
touch scripts/pipeline/__init__.py
touch tests/__init__.py
```

### Run Tests
```bash
# Install pytest if you haven't already
pip install pytest

# Run all tests with verbose output
pytest tests/test_pipeline.py -v

# Run a specific test
pytest tests/test_pipeline.py::test_hash_consistency -v
```

### Expected Output
```
tests/test_pipeline.py::test_hash_consistency PASSED
tests/test_pipeline.py::test_manifest_diff_new_file PASSED
tests/test_pipeline.py::test_manifest_diff_changed_file PASSED
tests/test_pipeline.py::test_chunk_determinism PASSED
```

If you see `ModuleNotFoundError: No module named 'scripts'`, make sure you created the `__init__.py` files above.
