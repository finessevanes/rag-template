# Phase 2: GraphRAG (Entity/Relationship Retrieval)

**Why**: When questions depend on relationships (ownership, dependencies, timelines).

Add folders
```bash
mkdir -p infra/neo4j scripts/graph
```

## Quickstart

Run Neo4j (Desktop or Aura). Save `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`.

Create `scripts/graph/build_graph.py` that:
- loops over data/processed/chunks.jsonl
- uses an LLM to extract entities and relations
- upserts to Neo4j via Cypher.

### Entity/Relation shape

```json
{"entities": [{"name":"Policy A","type":"Policy"}],
 "relations":[{"src":"Policy A","type":"SUPERSEDES","dst":"Policy B"}]}
```

### Query pattern (GraphRAG retrieve)
- Extract entities from the question (LLM).
- Cypher:
```cypher
MATCH (e:Entity) WHERE e.name IN $entities
MATCH p=(e)-[r*1..2]-(n) RETURN nodes(p) AS nodes, relationships(p) AS rels LIMIT 200
```
- Summarize nodes/edges into bullet facts → feed LLM with a “use only these facts” prompt.

### Add CLI
```bash
python scripts/graph/build_graph.py
python scripts/graph/ask_graph.py "Which policy overrides MFA exceptions?"
```

# Phase 3: Data Pipeline Engineering + Reliability

Goal: Make ingest→chunk→embed→index repeatable, measurable, idempotent.

Add

```bash
mkdir -p scripts/pipeline eval/results
```

**Pipeline contract**

- Inputs: files in data/raw
- Outputs: data/processed/chunks.jsonl, faiss.index
- Idempotency: content hash; skip unchanged docs
- Manifest: data/processed/manifest.json with counts, durations, hash

**Metrics to log (print + JSON)**
- Throughput: docs/min, chunks/min
- Failure rate: % failed chunks
- Freshness: seconds since last success
- Costs (est.): embedding tokens * price
- SLA: total wall time for rebuild

**Run**
```bash
python scripts/pipeline/run.py   # builds store + index, writes manifest + metrics json
```

# Phase 4: RAG Quality & Metrics (User-Facing + Eval)

**Per-request metrics (return in response + log)**
- latency_ms, ttft_ms
- prompt_tokens, completion_tokens
- k, similarity_mean
- unique_sources
- mode: vector | graph
- zero_hit: true/false (after thresholding)
- deflection: true/false (we said “insufficient evidence”)

**Offline eval (RAGAS)**

Create `eval/questions.jsonl` with 20–30 Q/A + refs

Script:
```bash
python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --mode vector
python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --mode graph
```
- Track: Faithfulness, Answer Correctness, Context Precision/Recall, Hit@K
- Output: eval/results/report.json

# Phase 5: Enterprise Integration (App Clone)

## API
- Create `apps/api/main.py` (FastAPI):
    - `POST /ask` (vector), POST /ask_graph (graph)
    - `GET /metrics` returns rolling averages + counts (from in-memory or file)
    - API key middleware (`X-API-Key`)

## Multi-tenant pattern
- Add `tenant_id` to chunk metadata at ingest
- Filter retrieval by `tenant_id` in queries

## Redaction (optional)
- Pre-return hook to redact emails, phones, secrets via regex

## Observability
- Add OpenTelemetry to FastAPI routes and to retrieve(), rerank(), llm_call()

## Web panel

- apps/web: simple page with:
    - text input, mode toggle (Vector/Graph)
    - answer box with collapsible citations
    - sidebar showing per-request metrics

## Run (dev)

```bash
# API
uvicorn apps.api.main:app --reload
# Web (e.g., vite or next)
npm run dev --prefix apps/web
```

# Phase 6: Vector DB Choices & When to Switch
- FAISS (now): fastest local start, zero infra.
- pgvector (next): SQL filters, durability, ops with Postgres.
- Managed (Pinecone/Weaviate): scale & convenience.

**Decision rule**
- Stay on FAISS until you need filters, multi-tenant durability, or remote scaling.

# Phase 7: Prompts (Copy/Paste)

## Vector RAG
```sql
Answer ONLY from the provided snippets. If insufficient, state what’s missing.
Return 3–6 sentences, then “Citations:” with [n] indexes.
```

## GraphRAG
```pqsql
Use ONLY the provided entities/relations to answer.
Map each claim to specific node(s)/edge(s) under “Evidence:”.
If insufficient, say exactly what is missing.
```

# Phase 8: Guardrails

- If no snippet passes similarity threshold or graph lacks supporting edges:
    - Return: “Insufficient evidence.”
    - Suggest 1–2 tweaks (e.g., “name the system,” “include date or team”).