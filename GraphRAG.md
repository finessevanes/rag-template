# Phase 2: GraphRAG (Entity/Relationship Retrieval)

**Why**: When questions depend on relationships (pod membership, predator-prey, migration patterns, social structures).

Add folders
```bash
mkdir -p infra/neo4j scripts/graph
```

## Setup

### 1. Install Dependencies

Create `requirements-graph.txt`:
```
neo4j>=5.14.0
openai>=1.3.0
python-dotenv>=1.0.0
```

Install:
```bash
pip install -r requirements-graph.txt
```

### 2. Configure Neo4j

Run Neo4j (Desktop or Aura). Save credentials to `.env`:
```bash
NEO4J_URI=neo4j+s://your-instance.databases.neo4j.io  # or bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
OPENAI_API_KEY=your_openai_key
```

### 3. Build the Graph

Create `scripts/graph/build_graph.py` that:
- loops over data/processed/chunks.jsonl
- uses an LLM to extract entities and relations
- upserts to Neo4j via Cypher.

### Entity/Relation shape

```json
{"entities": [{"name":"J-Pod","type":"Pod"}, {"name":"Chinook Salmon","type":"Prey"}],
 "relations":[{"src":"J-Pod","type":"HUNTS","dst":"Chinook Salmon"}]}
```

**Example entity types**: Orca, Pod, Location, Prey, Researcher, Behavior
**Example relation types**: BELONGS_TO, HUNTS, LIVES_IN, OBSERVED_BY, MIGRATES_TO, COMMUNICATES_WITH

### Query pattern (GraphRAG retrieve)
- Extract entities from the question (LLM).
- Cypher:
```cypher
MATCH (e:Entity) WHERE e.name IN $entities
MATCH p=(e)-[r*1..2]-(n) RETURN nodes(p) AS nodes, relationships(p) AS rels LIMIT 200
```
- Summarize nodes/edges into bullet facts → feed LLM with a "use only these facts" prompt.

### Run

Build the knowledge graph:
```bash
python scripts/graph/build_graph.py
```

Query via CLI:
```bash
python scripts/graph/ask_graph.py "What prey species does J-Pod hunt?"
python scripts/graph/ask_graph.py "What anatomical features help orcas hunt?"
python scripts/graph/ask_graph.py "How do orcas communicate?"
```

### Verify in Neo4j Browser

```cypher
// Count nodes and relationships
MATCH (n) RETURN count(n) as total_nodes;
MATCH ()-[r]->() RETURN count(r) as total_relations;

// Sample the graph
MATCH (e:Entity)-[r]->(e2:Entity)
RETURN e.name, type(r), e2.name
LIMIT 10;
```

### Documentation

See `docs/GraphRAG_Best_Practices.md` for:
- Entity extraction design decisions
- Query patterns and common pitfalls
- Debugging guide
- Best practices checklist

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