import os, time, glob, json
from pathlib import Path
from pypdf import PdfReader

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
        # add `.pdf` to the extension array
        if any(path.endswith(ext) for ext in [".txt",".md",".mdx",".pdf"]):
            if path.endswith(".pdf"):
                # Extract text from PDF
                reader = PdfReader(path)
                pdf_text = ""
                for page in reader.pages:
                    pdf_text += page.extract_text()
                texts.append((path, pdf_text))
            else:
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
    if len(entries) == 0:
        raise ValueError(f"No entries found to index. Please add documents to '{DOCS_DIR}' directory.")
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
