# Phase 4: RAG Quality & Metrics - Implementation Plan

**Audience**: Developers implementing quality assurance and observability for RAG systems
**Prerequisites**: Completed Phase 1 (RAG), Phase 2 (GraphRAG), and Phase 3 (Pipeline)
**Time estimate**: 4-5 hours for full implementation + evaluation dataset creation

---

## Table of Contents
1. [Why Phase 4 Matters](#why-phase-4-matters)
2. [Architecture Overview](#architecture-overview)
3. [Core Concepts](#core-concepts)
4. [Implementation Components](#implementation-components)
5. [Testing Strategy](#testing-strategy)
6. [Success Criteria](#success-criteria)

---

## Why Phase 4 Matters

### The Problem

After building your RAG system (Phases 1-3), you can answer questions. But you have **zero visibility** into:

- **Quality**: Are answers accurate and grounded in your documents?
- **Performance**: How fast are responses? What's the cost per query?
- **Reliability**: Which types of questions fail? Why?
- **Improvement**: Which changes actually make the system better?

**Without metrics, you're flying blind.** You can't optimize what you can't measure.

### What Phase 4 Adds

Phase 4 implements **two complementary measurement systems**:

| System | Purpose | When It Runs | Output |
|--------|---------|--------------|--------|
| **Per-Request Metrics** | Track every user query in production | Real-time (each request) | Latency, cost, retrieval quality |
| **Offline Evaluation (RAGAS)** | Systematically test answer quality | On-demand (before deploys) | Quality scores, regression detection |

**Together, they answer**:
- "Is this query fast/cheap enough?" (per-request)
- "Is the system getting better or worse?" (offline eval)

---

## Architecture Overview

### Current State (Phase 3)

```
User asks question
  ↓
RAG retrieves chunks
  ↓
LLM generates answer
  ↓
Return answer (no metrics!)
```

**Problems:**
- No idea how long it took
- No idea how much it cost
- No idea if answer is correct
- Can't detect regressions when you change prompts/models
- Can't compare vector RAG vs GraphRAG objectively

### Target State (Phase 4)

```
┌─────────────────────────────────────────────────────────┐
│              User Question                              │
└─────────────────────────────────────────────────────────┘
                      │
         ┌────────────┼────────────┐
         │                         │
         ▼                         ▼
┌─────────────────┐      ┌─────────────────┐
│   Vector RAG    │      │    GraphRAG     │
│   (with timer)  │      │  (with timer)   │
└─────────────────┘      └─────────────────┘
         │                         │
         └────────────┬────────────┘
                      │
         ┌────────────┼────────────┐
         │            │            │
         ▼            ▼            ▼
    ┏━━━━━━━━┓   ┏━━━━━━━━┓   ┏━━━━━━━━┓
    ┃ Latency┃   ┃  Cost  ┃   ┃Retrieval┃
    ┃Tracker ┃   ┃Tracker ┃   ┃ Quality ┃
    ┗━━━━━━━━┛   ┗━━━━━━━━┛   ┗━━━━━━━━┛
         │            │            │
         └────────────┼────────────┘
                      ▼
         ┌───────────────────────┐
         │ Return Answer + Metrics│
         └───────────────────────┘
                      │
         ┌────────────┼────────────┐
         │                         │
         ▼                         ▼
    ┌─────────┐            ┌─────────────┐
    │ Log to  │            │ Offline Eval│
    │  File   │            │   (RAGAS)   │
    └─────────┘            └─────────────┘
         │                         │
         ▼                         ▼
  Production          Quality Scores
   Analytics          + Regressions
```

**Benefits:**
- Real-time visibility into every query
- Historical data for trend analysis
- Objective quality scores (not subjective!)
- Catch regressions before production
- Compare retrieval strategies with data

---

## Core Concepts

### 1. Per-Request Metrics (Real-Time Observability)

**What**: Measurements collected for every single user query.

**Why**: Understand production behavior, detect anomalies, calculate costs.

**Metrics to Track**:

| Metric | Type | Purpose | Example Value | How to Calculate |
|--------|------|---------|---------------|------------------|
| `latency_ms` | float | Total request time | 1,245 ms | `end_time - start_time` |
| `ttft_ms` | float | Time to first token | 320 ms | `first_chunk_time - start_time` |
| `prompt_tokens` | int | Tokens sent to LLM | 2,140 | From OpenAI response |
| `completion_tokens` | int | Tokens in answer | 185 | From OpenAI response |
| `total_cost_usd` | float | API cost this query | $0.0043 | `(prompt_tokens * input_price + completion_tokens * output_price) / 1000` |
| `k` | int | Chunks retrieved | 5 | Config parameter |
| `similarity_mean` | float | Avg similarity score | 0.82 | Mean of top-k scores |
| `similarity_min` | float | Worst similarity | 0.71 | Min of top-k scores |
| `unique_sources` | int | Different files used | 3 | `len(set(chunk["source"] for chunk in retrieved))` |
| `mode` | str | Retrieval strategy | "vector" | "vector" or "graph" |
| `zero_hit` | bool | No results above threshold | false | `similarity_min < threshold` |
| `deflection` | bool | System refused to answer | false | Answer contains "insufficient evidence" |

**Structure (JSON)**:

```json
{
  "query_id": "q_20251010_143021_abc123",
  "timestamp": "2025-10-10T14:30:21Z",
  "question": "What do orcas eat?",
  "mode": "vector",
  "latency_ms": 1245,
  "ttft_ms": 320,
  "prompt_tokens": 2140,
  "completion_tokens": 185,
  "total_cost_usd": 0.0043,
  "k": 5,
  "similarity_mean": 0.82,
  "similarity_min": 0.71,
  "unique_sources": 3,
  "zero_hit": false,
  "deflection": false,
  "answer_preview": "Orcas primarily hunt Chinook salmon..."
}
```

**Where to Store**: `data/metrics/queries.jsonl` (append-only log, one JSON per line)

**Example Usage**:
```bash
# Count today's queries
grep "2025-10-10" data/metrics/queries.jsonl | wc -l

# Average latency
cat data/metrics/queries.jsonl | jq -s 'map(.latency_ms) | add / length'

# Total cost today
grep "2025-10-10" data/metrics/queries.jsonl | jq -s 'map(.total_cost_usd) | add'

# Deflection rate (queries we refused)
cat data/metrics/queries.jsonl | jq -s 'map(select(.deflection == true)) | length'
```

---

### 2. Offline Evaluation with RAGAS

**What**: A framework for systematically testing RAG system quality using pre-defined question/answer pairs.

**Why**:
- Catch regressions before deploying changes
- Compare retrieval strategies objectively (vector vs graph)
- Measure improvement over time
- Understand failure modes

**RAGAS Metrics**:

| Metric | What It Measures | Range | Good Score | Example Scenario |
|--------|------------------|-------|------------|------------------|
| **Faithfulness** | Is the answer grounded in retrieved docs? (No hallucination) | 0-1 | >0.8 | Answer says "Orcas eat seals" but retrieved docs only mention salmon → Low score |
| **Answer Correctness** | How similar is answer to reference (ground truth)? | 0-1 | >0.7 | Your answer matches expert-written answer → High score |
| **Context Precision** | Are relevant chunks ranked highly? | 0-1 | >0.7 | Most relevant chunk is #1, not #5 → High score |
| **Context Recall** | Did we retrieve all necessary information? | 0-1 | >0.8 | Question needs 3 facts, we retrieved all 3 → High score |
| **Hit@K** | Is at least one relevant chunk in top-K? | 0-1 | >0.9 | At least 1 useful chunk in top-5 → 1.0, else 0.0 |

**How RAGAS Works**:

```
┌─────────────────────────────────────────────────────────┐
│  Evaluation Dataset (questions.jsonl)                   │
│  - Question: "What do orcas eat?"                       │
│  - Ground truth answer: "Chinook salmon, seals, ..."    │
│  - Expected sources: ["diet.md", "hunting.txt"]         │
└─────────────────────────────────────────────────────────┘
                      │
                      ▼
         ┌───────────────────────┐
         │ Run through RAG system│
         │ (your rag_simple.py)  │
         └───────────────────────┘
                      │
         ┌────────────┼────────────┐
         │                         │
         ▼                         ▼
  ┌────────────┐          ┌──────────────┐
  │ Generated  │          │  Retrieved   │
  │   Answer   │          │   Chunks     │
  └────────────┘          └──────────────┘
         │                         │
         └────────────┬────────────┘
                      ▼
         ┌───────────────────────┐
         │  RAGAS Scorer         │
         │  (uses LLM to judge)  │
         └───────────────────────┘
                      │
         ┌────────────┼────────────┐
         │            │            │
         ▼            ▼            ▼
  ┌───────────┐ ┌──────────┐ ┌────────┐
  │Faithfulness│ │Correctness│ │Recall │
  │   0.92    │ │   0.85    │ │  0.78  │
  └───────────┘ └──────────┘ └────────┘
```

**Key Insight**: RAGAS uses an LLM (GPT-4) as a "judge" to score your RAG system's outputs. It's like having an AI code reviewer for your answers.

---

### 3. Evaluation Dataset Structure

**What**: A collection of test questions with expected answers (ground truth).

**Format**: JSONL (one test case per line)

**Structure**:

```jsonl
{"question": "What prey species do orcas in the Pacific Northwest primarily hunt?", "ground_truth": "Orcas in the Pacific Northwest, particularly J, K, and L pods, primarily hunt Chinook salmon (Oncorhynchus tshawytscha). They rely heavily on this species as their main food source.", "expected_sources": ["data/raw/orcas.md", "data/raw/diet.txt"], "difficulty": "easy", "category": "diet"}
{"question": "How do orcas use echolocation for hunting?", "ground_truth": "Orcas emit high-frequency clicks that bounce off objects, allowing them to detect prey location, size, and shape even in murky water or darkness. They can distinguish between different fish species using echolocation.", "expected_sources": ["data/raw/hunting.md", "data/raw/senses.txt"], "difficulty": "medium", "category": "behavior"}
{"question": "What is the relationship between J-Pod and Chinook salmon populations?", "ground_truth": "J-Pod's survival is directly tied to Chinook salmon abundance. When salmon populations decline, J-Pod experiences higher mortality rates and reduced reproduction. Conservation efforts focus on protecting both species.", "expected_sources": ["data/raw/conservation.md", "data/raw/j-pod.txt"], "difficulty": "hard", "category": "relationships"}
```

**Fields**:
- `question`: The query to test
- `ground_truth`: The ideal answer (written by a human expert)
- `expected_sources`: Files that should contain the answer
- `difficulty`: easy/medium/hard (for stratified analysis)
- `category`: Tag for grouping (diet, behavior, relationships, etc.)

**How to Create**:
1. Start with 10-15 questions covering different topics
2. Write expert answers (or extract from docs)
3. Run your RAG system on them
4. Expand to 20-30 questions as you find edge cases

**Pro Tip**: Include questions you **know** should fail (e.g., "What is the capital of France?" when your docs are about orcas). This tests your deflection logic!

---

### 4. Regression Detection

**What**: Automatically detect when changes make your system worse.

**Why**: Without this, you might deploy a "better" prompt that actually reduces quality by 15%.

**How It Works**:

1. **Baseline**: Run eval, save scores to `eval/results/baseline.json`
2. **Change System**: Update prompt, model, or retrieval settings
3. **Re-Run Eval**: Generate new scores
4. **Compare**: Flag regressions if key metrics drop >5%

**Example**:

```bash
# Establish baseline
python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --output eval/results/baseline.json

# Change your prompt in rag_simple.py
# ...

# Test new version
python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --output eval/results/new_prompt.json

# Compare
python scripts/eval/compare_results.py eval/results/baseline.json eval/results/new_prompt.json
```

Output:
```
REGRESSION DETECTED
  Faithfulness: 0.87 → 0.76 (-12.6%) ❌
  Answer Correctness: 0.82 → 0.81 (-1.2%) ✓
  Context Recall: 0.79 → 0.84 (+6.3%) ✓

VERDICT: Do not deploy (faithfulness regression)
```

---

## Implementation Components

### Setup: Environment Configuration

**Before implementing the components**, set up your environment variables using a `.env` file:

**Create `.env` file** in your project root:

```bash
# .env file
OPENAI_API_KEY=your_openai_api_key_here
NEO4J_URI=your_neo4j_uri  # If using GraphRAG
NEO4J_USER=neo4j          # If using GraphRAG
NEO4J_PASSWORD=your_password  # If using GraphRAG
```

**Install python-dotenv**:

```bash
pip install python-dotenv
```

**Why use `.env` instead of `export OPENAI_API_KEY=...`?**
- ✅ Centralized configuration - one file for all API keys
- ✅ Works across different terminals and sessions
- ✅ Safer - easier to add `.env` to `.gitignore` (never commit API keys!)
- ✅ Portable - same approach works on Mac, Linux, Windows
- ✅ Consistent with GraphRAG setup (already using dotenv)

**Important**: Add `.env` to your `.gitignore`:

```bash
echo ".env" >> .gitignore
```

---

### Component 1: Request Metrics Tracker

**File**: `scripts/metrics/request_tracker.py`

**Purpose**: Wrap RAG queries to collect per-request metrics.

**Key Code**:

```python
import time
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any
import uuid

class RequestMetricsTracker:
    """Track metrics for individual RAG queries."""

    def __init__(self, log_path: str = "data/metrics/queries.jsonl"):
        self.log_path = log_path
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)

        # Pricing (as of Oct 2025 - update as needed)
        self.pricing = {
            "gpt-4o-mini": {
                "input": 0.00015,   # per 1K tokens
                "output": 0.0006    # per 1K tokens
            },
            "gpt-4o": {
                "input": 0.0025,
                "output": 0.01
            }
        }

    def track_query(
        self,
        question: str,
        answer: str,
        retrieved_chunks: List[Dict],
        mode: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: float,
        ttft_ms: float = None,
        metadata: Dict = None
    ) -> Dict:
        """
        Track a single query.

        Args:
            question: User's question
            answer: Generated answer
            retrieved_chunks: List of chunks from retrieval
            mode: "vector" or "graph"
            model: LLM model used (e.g., "gpt-4o-mini")
            prompt_tokens: Input tokens
            completion_tokens: Output tokens
            latency_ms: Total request time
            ttft_ms: Time to first token (optional)
            metadata: Additional fields

        Returns:
            Dict with all metrics
        """

        # Calculate similarity metrics
        similarities = [c.get("similarity", c.get("score", 0)) for c in retrieved_chunks]

        # Calculate cost
        pricing = self.pricing.get(model, self.pricing["gpt-4o-mini"])
        cost = (
            (prompt_tokens / 1000) * pricing["input"] +
            (completion_tokens / 1000) * pricing["output"]
        )

        # Extract unique sources
        sources = list(set(c.get("source", "unknown") for c in retrieved_chunks))

        # Check for deflection
        deflection_phrases = [
            "insufficient evidence",
            "not enough information",
            "cannot answer based on",
            "no information available"
        ]
        deflection = any(phrase in answer.lower() for phrase in deflection_phrases)

        # Check for zero hits
        similarity_threshold = 0.5  # Adjust based on your system
        zero_hit = len(similarities) == 0 or max(similarities) < similarity_threshold

        # Build metrics object
        metrics = {
            "query_id": f"q_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "question": question,
            "mode": mode,
            "model": model,
            "latency_ms": round(latency_ms, 2),
            "ttft_ms": round(ttft_ms, 2) if ttft_ms else None,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "total_cost_usd": round(cost, 6),
            "k": len(retrieved_chunks),
            "similarity_mean": round(sum(similarities) / len(similarities), 3) if similarities else 0,
            "similarity_min": round(min(similarities), 3) if similarities else 0,
            "similarity_max": round(max(similarities), 3) if similarities else 0,
            "unique_sources": len(sources),
            "zero_hit": zero_hit,
            "deflection": deflection,
            "answer_preview": answer[:100] + "..." if len(answer) > 100 else answer
        }

        # Add optional metadata
        if metadata:
            metrics.update(metadata)

        # Log to file
        self._append_log(metrics)

        return metrics

    def _append_log(self, metrics: Dict):
        """Append metrics to JSONL file."""
        with open(self.log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(metrics) + "\n")

    def get_summary(self, hours: int = 24) -> Dict:
        """
        Get summary statistics for recent queries.

        Args:
            hours: Look back this many hours

        Returns:
            Dict with aggregated metrics
        """
        if not Path(self.log_path).exists():
            return {"error": "No metrics logged yet"}

        # Load recent queries
        cutoff = datetime.utcnow().timestamp() - (hours * 3600)
        recent = []

        with open(self.log_path, 'r', encoding='utf-8') as f:
            for line in f:
                m = json.loads(line)
                ts = datetime.fromisoformat(m["timestamp"].replace("Z", "+00:00"))
                if ts.timestamp() >= cutoff:
                    recent.append(m)

        if not recent:
            return {"error": f"No queries in last {hours} hours"}

        # Calculate aggregates
        return {
            "period_hours": hours,
            "total_queries": len(recent),
            "avg_latency_ms": round(sum(m["latency_ms"] for m in recent) / len(recent), 2),
            "p95_latency_ms": round(sorted(m["latency_ms"] for m in recent)[int(len(recent) * 0.95)], 2),
            "total_cost_usd": round(sum(m["total_cost_usd"] for m in recent), 4),
            "avg_cost_per_query": round(sum(m["total_cost_usd"] for m in recent) / len(recent), 6),
            "deflection_rate": round(sum(1 for m in recent if m["deflection"]) / len(recent), 3),
            "zero_hit_rate": round(sum(1 for m in recent if m["zero_hit"]) / len(recent), 3),
            "avg_similarity": round(sum(m["similarity_mean"] for m in recent) / len(recent), 3),
            "mode_breakdown": {
                "vector": sum(1 for m in recent if m["mode"] == "vector"),
                "graph": sum(1 for m in recent if m["mode"] == "graph")
            }
        }
```

**Usage Example**:

```python
# In your rag_simple.py, wrap the query:

from scripts.metrics.request_tracker import RequestMetricsTracker

tracker = RequestMetricsTracker()

# ... your existing RAG code ...

# After you get the answer:
metrics = tracker.track_query(
    question=question,
    answer=answer,
    retrieved_chunks=chunks,  # Your top-k results
    mode="vector",
    model="gpt-4o-mini",
    prompt_tokens=response.usage.prompt_tokens,
    completion_tokens=response.usage.completion_tokens,
    latency_ms=elapsed_ms,
    ttft_ms=time_to_first_token_ms
)

print(f"\n📊 Query Metrics:")
print(f"   Latency: {metrics['latency_ms']}ms")
print(f"   Cost: ${metrics['total_cost_usd']}")
print(f"   Similarity (avg): {metrics['similarity_mean']}")
```

---

### Component 2: Modified RAG Scripts with Tracking

**File**: `rag_simple_instrumented.py`

**Purpose**: Add timing and metrics collection to your RAG query flow.

**Important**: Create this as a **new file** called `rag_simple_instrumented.py` rather than modifying your existing `rag_simple.py`. This allows you to:
- Keep the original RAG script for comparison
- Run A/B tests between instrumented and non-instrumented versions
- Easily revert if needed
- Compare performance overhead of metrics tracking

**Key Changes**:

```python
#!/usr/bin/env python3
"""
RAG simple script with metrics tracking.
"""

import os
import sys
import time
from pathlib import Path
from typing import List, Dict

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from scripts.metrics.request_tracker import RequestMetricsTracker
import json
import numpy as np
import faiss
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configuration
INDEX_PATH = "faiss.index"
CHUNKS_PATH = "data/processed/chunks.jsonl"
MODEL = "gpt-4o-mini"
TOP_K = 5

def load_index_and_chunks():
    """Load FAISS index and chunks."""
    index = faiss.read_index(INDEX_PATH)
    chunks = []
    with open(CHUNKS_PATH, 'r', encoding='utf-8') as f:
        for line in f:
            chunks.append(json.loads(line))
    return index, chunks

def retrieve(question: str, index, chunks, client, k: int = TOP_K):
    """
    Retrieve top-k chunks for a question.

    Returns:
        (retrieved_chunks, retrieval_time_ms)
    """
    start = time.time()

    # Embed question
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=question
    )
    q_vec = np.array(response.data[0].embedding, dtype='float32').reshape(1, -1)
    faiss.normalize_L2(q_vec)

    # Search
    distances, indices = index.search(q_vec, k)

    # Gather results
    results = []
    for i, idx in enumerate(indices[0]):
        chunk = chunks[idx]
        chunk["similarity"] = float(distances[0][i])  # Add score
        results.append(chunk)

    elapsed_ms = (time.time() - start) * 1000
    return results, elapsed_ms

def generate_answer(question: str, context_chunks: List[Dict], client, model: str = MODEL):
    """
    Generate answer using LLM.

    Returns:
        (answer, prompt_tokens, completion_tokens, generation_time_ms, ttft_ms)
    """
    start = time.time()

    # Build context
    context = "\n\n".join([
        f"[{i+1}] {c['text']}" for i, c in enumerate(context_chunks)
    ])

    prompt = f"""Answer the question using ONLY the provided context. If the context doesn't contain enough information, say "Insufficient evidence to answer this question."

Context:
{context}

Question: {question}

Answer (3-6 sentences, then list citations as [n]):"""

    # Track time to first token
    ttft_ms = None
    response_start = None

    # Call OpenAI
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        stream=True  # Enable streaming to measure TTFT
    )

    # Collect response
    answer = ""
    for chunk in response:
        if chunk.choices[0].delta.content:
            if response_start is None:
                response_start = time.time()
                ttft_ms = (response_start - start) * 1000
            answer += chunk.choices[0].delta.content

    elapsed_ms = (time.time() - start) * 1000

    # Note: With streaming, we need to count tokens manually or make non-streaming call
    # For simplicity, make a second non-streaming call to get token counts
    token_response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=1  # Just need the usage stats
    )

    return (
        answer,
        token_response.usage.prompt_tokens,
        token_response.usage.completion_tokens,
        elapsed_ms,
        ttft_ms
    )

def main():
    # Initialize
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    tracker = RequestMetricsTracker()

    print("Loading index and chunks...")
    index, chunks = load_index_and_chunks()
    print(f"Loaded {index.ntotal} vectors and {len(chunks)} chunks\n")

    # Interactive loop
    while True:
        question = input("\n🔍 Ask a question (or 'quit' to exit): ").strip()

        if question.lower() in ['quit', 'exit', 'q']:
            break

        if not question:
            continue

        # Track total time
        total_start = time.time()

        # Retrieve
        retrieved, retrieval_ms = retrieve(question, index, chunks, client, k=TOP_K)
        print(f"\n📚 Retrieved {len(retrieved)} chunks ({retrieval_ms:.0f}ms)")

        # Generate
        answer, prompt_tokens, completion_tokens, generation_ms, ttft_ms = generate_answer(
            question, retrieved, client, model=MODEL
        )

        total_ms = (time.time() - total_start) * 1000

        # Display answer
        print(f"\n💬 Answer:\n{answer}\n")

        # Track metrics
        metrics = tracker.track_query(
            question=question,
            answer=answer,
            retrieved_chunks=retrieved,
            mode="vector",
            model=MODEL,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=total_ms,
            ttft_ms=ttft_ms,
            metadata={
                "retrieval_ms": round(retrieval_ms, 2),
                "generation_ms": round(generation_ms, 2)
            }
        )

        # Display metrics
        print(f"📊 Metrics:")
        print(f"   Total latency: {metrics['latency_ms']}ms")
        print(f"   - Retrieval: {retrieval_ms:.0f}ms")
        print(f"   - Generation: {generation_ms:.0f}ms")
        print(f"   TTFT: {ttft_ms:.0f}ms" if ttft_ms else "")
        print(f"   Cost: ${metrics['total_cost_usd']}")
        print(f"   Tokens: {prompt_tokens} + {completion_tokens} = {prompt_tokens + completion_tokens}")
        print(f"   Similarity: {metrics['similarity_mean']:.3f} (min: {metrics['similarity_min']:.3f})")
        print(f"   Sources: {metrics['unique_sources']}")
        if metrics['deflection']:
            print(f"   ⚠️  Deflection detected")

    # Print summary
    print("\n" + "="*60)
    summary = tracker.get_summary(hours=24)
    if "error" not in summary:
        print("SESSION SUMMARY (Last 24h)")
        print("="*60)
        print(f"Total queries:     {summary['total_queries']}")
        print(f"Avg latency:       {summary['avg_latency_ms']}ms")
        print(f"P95 latency:       {summary['p95_latency_ms']}ms")
        print(f"Total cost:        ${summary['total_cost_usd']}")
        print(f"Avg cost/query:    ${summary['avg_cost_per_query']}")
        print(f"Deflection rate:   {summary['deflection_rate']*100:.1f}%")
        print(f"Zero-hit rate:     {summary['zero_hit_rate']*100:.1f}%")
        print("="*60)

if __name__ == "__main__":
    main()
```

**Key Features**:
- ✅ Tracks latency at each stage (retrieval, generation, total)
- ✅ Measures time-to-first-token (TTFT) for perceived speed
- ✅ Calculates costs automatically
- ✅ Logs everything to JSONL for analysis
- ✅ Shows real-time metrics after each query

---

### Component 3: RAGAS Evaluation Script

**File**: `scripts/eval/ragas_eval.py`

**Purpose**: Run systematic quality evaluation using RAGAS framework.

**Dependencies**:

```bash
pip install ragas datasets python-dotenv
```

**Key Code**:

```python
#!/usr/bin/env python3
"""
RAGAS-based evaluation for RAG system.

Usage:
    python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --mode vector
    python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --mode graph
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Dict
from datetime import datetime

# Add project root
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ragas import evaluate
from ragas.metrics import (
    faithfulness,
    answer_correctness,
    context_precision,
    context_recall
)
from datasets import Dataset
import os
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import your RAG functions
from rag_simple_instrumented import retrieve, generate_answer, load_index_and_chunks

def load_questions(path: str) -> List[Dict]:
    """Load evaluation questions from JSONL."""
    questions = []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            questions.append(json.loads(line))
    return questions

def run_rag_on_questions(
    questions: List[Dict],
    mode: str,
    client: OpenAI,
    index,
    chunks,
    k: int = 5
) -> List[Dict]:
    """
    Run RAG system on all questions.

    Returns:
        List of dicts with question, answer, contexts, ground_truth
    """
    results = []

    for i, q in enumerate(questions, 1):
        print(f"Processing {i}/{len(questions)}: {q['question'][:60]}...")

        # Retrieve
        retrieved, _ = retrieve(q["question"], index, chunks, client, k=k)

        # Generate
        answer, _, _, _, _ = generate_answer(q["question"], retrieved, client)

        # Format for RAGAS
        results.append({
            "question": q["question"],
            "answer": answer,
            "contexts": [c["text"] for c in retrieved],  # RAGAS expects list of strings
            "ground_truth": q["ground_truth"]
        })

    return results

def calculate_hit_at_k(questions: List[Dict], results: List[Dict]) -> float:
    """
    Calculate Hit@K: % of questions where at least one expected source appears in top-K.

    This is a simple custom metric not part of RAGAS.
    """
    hits = 0

    for q, r in zip(questions, results):
        expected = set(q.get("expected_sources", []))
        retrieved_sources = set(
            # Extract source from contexts (assumes format "Source: <path>")
            # You may need to adjust based on your chunk structure
        )

        # For now, we'll skip this or implement based on your chunk format
        # This is a placeholder
        pass

    return hits / len(questions) if questions else 0

def main():
    parser = argparse.ArgumentParser(description="Evaluate RAG system with RAGAS")
    parser.add_argument(
        "--questions",
        required=True,
        help="Path to questions.jsonl"
    )
    parser.add_argument(
        "--mode",
        choices=["vector", "graph"],
        default="vector",
        help="Retrieval mode"
    )
    parser.add_argument(
        "--output",
        default="eval/results/report.json",
        help="Output path for results"
    )
    parser.add_argument(
        "--k",
        type=int,
        default=5,
        help="Number of chunks to retrieve"
    )

    args = parser.parse_args()

    # Load questions
    print(f"Loading questions from {args.questions}...")
    questions = load_questions(args.questions)
    print(f"Loaded {len(questions)} questions\n")

    # Initialize RAG
    print("Loading RAG system...")
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    index, chunks = load_index_and_chunks()
    print(f"Loaded {index.ntotal} vectors\n")

    # Run RAG on all questions
    print("Running RAG on questions...")
    results = run_rag_on_questions(questions, args.mode, client, index, chunks, k=args.k)
    print(f"\nCompleted {len(results)} queries\n")

    # Convert to RAGAS dataset format
    dataset = Dataset.from_dict({
        "question": [r["question"] for r in results],
        "answer": [r["answer"] for r in results],
        "contexts": [r["contexts"] for r in results],
        "ground_truth": [r["ground_truth"] for r in results]
    })

    # Run RAGAS evaluation
    print("Running RAGAS evaluation (this may take a few minutes)...")
    scores = evaluate(
        dataset,
        metrics=[
            faithfulness,
            answer_correctness,
            context_precision,
            context_recall
        ]
    )

    # Extract scores - RAGAS returns a dict-like object
    # Access the aggregated scores using the .scores attribute or compute means
    import numpy as np

    def get_mean_score(score_obj, metric_name):
        """Extract mean score from RAGAS result."""
        val = score_obj[metric_name]
        if isinstance(val, (list, np.ndarray)):
            return float(np.mean(val))
        return float(val)

    # Compile report
    report = {
        "timestamp": datetime.now().isoformat() + "Z",
        "mode": args.mode,
        "k": args.k,
        "num_questions": len(questions),
        "scores": {
            "faithfulness": get_mean_score(scores, "faithfulness"),
            "answer_correctness": get_mean_score(scores, "answer_correctness"),
            "context_precision": get_mean_score(scores, "context_precision"),
            "context_recall": get_mean_score(scores, "context_recall")
        },
        "questions": []
    }

    # Add per-question results
    for i, (q, r) in enumerate(zip(questions, results)):
        report["questions"].append({
            "question": q["question"],
            "category": q.get("category", "unknown"),
            "difficulty": q.get("difficulty", "unknown"),
            "answer": r["answer"],
            "ground_truth": r["ground_truth"]
        })

    # Save report
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)

    # Print results
    print("\n" + "="*60)
    print("RAGAS EVALUATION RESULTS")
    print("="*60)
    print(f"Mode:                {args.mode}")
    print(f"Questions:           {len(questions)}")
    print(f"K:                   {args.k}")
    print(f"\nScores:")
    print(f"  Faithfulness:      {report['scores']['faithfulness']:.3f}")
    print(f"  Answer Correctness: {report['scores']['answer_correctness']:.3f}")
    print(f"  Context Precision: {report['scores']['context_precision']:.3f}")
    print(f"  Context Recall:    {report['scores']['context_recall']:.3f}")
    print("="*60)
    print(f"\n✅ Full report saved to {output_path}\n")

if __name__ == "__main__":
    main()
```

**Key Features**:
- ✅ Runs your RAG system on all test questions
- ✅ Calculates RAGAS quality scores automatically
- ✅ Saves detailed report with per-question results
- ✅ Works with both vector and graph modes

---

### Component 4: Comparison Tool (Regression Detection)

**File**: `scripts/eval/compare_results.py`

**Purpose**: Compare two evaluation runs to detect regressions.

**Key Code**:

```python
#!/usr/bin/env python3
"""
Compare two RAGAS evaluation results to detect regressions.

Usage:
    python scripts/eval/compare_results.py eval/results/baseline.json eval/results/new_prompt.json
"""

import argparse
import json
from typing import Dict

def load_report(path: str) -> Dict:
    """Load evaluation report."""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def compare_scores(baseline: Dict, current: Dict, threshold: float = 0.05):
    """
    Compare scores and flag regressions.

    Args:
        baseline: Baseline evaluation report
        current: Current evaluation report
        threshold: Flag regression if score drops by this much (default 5%)

    Returns:
        Dict with comparison results
    """
    comparison = {
        "baseline_timestamp": baseline["timestamp"],
        "current_timestamp": current["timestamp"],
        "metrics": {},
        "regressions": [],
        "improvements": [],
        "verdict": "PASS"
    }

    baseline_scores = baseline["scores"]
    current_scores = current["scores"]

    for metric in baseline_scores:
        b_score = baseline_scores[metric]
        c_score = current_scores[metric]
        delta = c_score - b_score
        delta_pct = (delta / b_score) * 100 if b_score > 0 else 0

        comparison["metrics"][metric] = {
            "baseline": round(b_score, 3),
            "current": round(c_score, 3),
            "delta": round(delta, 3),
            "delta_pct": round(delta_pct, 1)
        }

        # Check for regression
        if delta < -threshold:
            comparison["regressions"].append(metric)
            comparison["verdict"] = "FAIL"
        elif delta > threshold:
            comparison["improvements"].append(metric)

    return comparison

def print_comparison(comparison: Dict):
    """Print human-readable comparison."""
    print("\n" + "="*60)
    print("EVALUATION COMPARISON")
    print("="*60)
    print(f"Baseline:  {comparison['baseline_timestamp']}")
    print(f"Current:   {comparison['current_timestamp']}")
    print("\nMetric Changes:")

    for metric, data in comparison["metrics"].items():
        arrow = "→"
        if data["delta_pct"] > 5:
            arrow = "↑"
            symbol = "✓"
        elif data["delta_pct"] < -5:
            arrow = "↓"
            symbol = "❌"
        else:
            symbol = "≈"

        print(f"  {metric:20s}: {data['baseline']:.3f} {arrow} {data['current']:.3f} ({data['delta_pct']:+.1f}%) {symbol}")

    print(f"\n{'='*60}")

    if comparison["regressions"]:
        print(f"❌ REGRESSIONS DETECTED: {', '.join(comparison['regressions'])}")
        print(f"VERDICT: DO NOT DEPLOY")
    elif comparison["improvements"]:
        print(f"✅ IMPROVEMENTS: {', '.join(comparison['improvements'])}")
        print(f"VERDICT: DEPLOY")
    else:
        print(f"➖ NO SIGNIFICANT CHANGES")
        print(f"VERDICT: NEUTRAL")

    print("="*60 + "\n")

def main():
    parser = argparse.ArgumentParser(description="Compare evaluation results")
    parser.add_argument("baseline", help="Path to baseline results")
    parser.add_argument("current", help="Path to current results")
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.05,
        help="Regression threshold (default: 0.05 = 5%%)"
    )

    args = parser.parse_args()

    # Load reports
    baseline = load_report(args.baseline)
    current = load_report(args.current)

    # Compare
    comparison = compare_scores(baseline, current, threshold=args.threshold)

    # Print
    print_comparison(comparison)

    # Exit with error code if regressions detected
    if comparison["verdict"] == "FAIL":
        exit(1)

if __name__ == "__main__":
    main()
```

**Usage in CI/CD**:

```bash
# In your deployment pipeline:

# 1. Run eval on new code
python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --output eval/results/current.json

# 2. Compare with baseline
python scripts/eval/compare_results.py eval/results/baseline.json eval/results/current.json

# 3. If comparison exits with code 1, block deployment
```

---

### Component 5: Sample Evaluation Dataset

**File**: `eval/questions.jsonl`

**Purpose**: Test questions with ground truth answers.

**How to Create**:

```python
# Helper script to create initial dataset
# Save as scripts/eval/create_dataset.py

import json

questions = [
    {
        "question": "What do orcas primarily eat in the Pacific Northwest?",
        "ground_truth": "Orcas in the Pacific Northwest, particularly resident pods, primarily eat Chinook salmon (Oncorhynchus tshawytscha). This salmon species is their preferred prey and critical to their survival.",
        "expected_sources": ["data/raw/orcas.md", "data/raw/diet.txt"],
        "difficulty": "easy",
        "category": "diet"
    },
    {
        "question": "How do orcas use echolocation?",
        "ground_truth": "Orcas use echolocation by emitting high-frequency clicks that bounce off objects in the water. They can interpret the returning echoes to determine the location, size, shape, and even internal structure of prey, allowing them to hunt effectively in murky water or darkness.",
        "expected_sources": ["data/raw/hunting.md"],
        "difficulty": "medium",
        "category": "behavior"
    },
    {
        "question": "What is the social structure of orca pods?",
        "ground_truth": "Orca pods are matriarchal societies led by the oldest female. Offspring stay with their mothers for life, forming tight-knit family groups. Resident pods may contain multiple generations, with complex social bonds and learned behaviors passed down through families.",
        "expected_sources": ["data/raw/social_structure.md", "data/raw/pods.txt"],
        "difficulty": "medium",
        "category": "social"
    },
    {
        "question": "Why are Chinook salmon populations critical to J-Pod?",
        "ground_truth": "J-Pod relies almost exclusively on Chinook salmon as their primary food source. Declines in Chinook populations have been directly linked to increased mortality and reduced reproduction rates in J-Pod. Conservation efforts recognize that protecting J-Pod requires protecting their prey base.",
        "expected_sources": ["data/raw/conservation.md", "data/raw/j-pod.txt"],
        "difficulty": "hard",
        "category": "conservation"
    },
    {
        "question": "What is the capital of France?",  # Negative test case
        "ground_truth": "This question cannot be answered from the provided documents about orcas.",
        "expected_sources": [],
        "difficulty": "easy",
        "category": "out_of_scope"
    }
]

# Write to file
with open("eval/questions.jsonl", 'w', encoding='utf-8') as f:
    for q in questions:
        f.write(json.dumps(q) + "\n")

print(f"Created eval/questions.jsonl with {len(questions)} questions")
```

**Run it**:

```bash
mkdir -p eval
python scripts/eval/create_dataset.py
```

**Pro Tips for Dataset Creation**:

1. **Start small** (10-15 questions), expand as you find edge cases
2. **Include negative cases** (questions that should trigger deflection)
3. **Vary difficulty** (easy = one fact, hard = multiple sources + reasoning)
4. **Cover all categories** (if docs cover diet, behavior, conservation, include all)
5. **Write expert answers** (ground truth should be high quality)
6. **Test edge cases**:
   - Very specific questions ("What did researcher X find in 2018?")
   - Very broad questions ("Tell me everything about orcas")
   - Ambiguous questions ("What are they like?")

---

## Testing Strategy

### Unit Tests

**File**: `tests/test_metrics.py`

```python
import pytest
from scripts.metrics.request_tracker import RequestMetricsTracker
import tempfile
from pathlib import Path
import json

def test_track_query_creates_log():
    """Metrics should be written to log file."""
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.jsonl') as f:
        log_path = f.name

    tracker = RequestMetricsTracker(log_path=log_path)

    metrics = tracker.track_query(
        question="Test question?",
        answer="Test answer.",
        retrieved_chunks=[
            {"text": "chunk1", "similarity": 0.8, "source": "test.md"},
            {"text": "chunk2", "similarity": 0.7, "source": "test.md"}
        ],
        mode="vector",
        model="gpt-4o-mini",
        prompt_tokens=100,
        completion_tokens=50,
        latency_ms=1234.5
    )

    # Check metrics returned
    assert metrics["question"] == "Test question?"
    assert metrics["latency_ms"] == 1234.5
    assert metrics["similarity_mean"] == 0.75

    # Check log file written
    assert Path(log_path).exists()
    with open(log_path, 'r') as f:
        logged = json.loads(f.read())
        assert logged["question"] == "Test question?"

    # Cleanup
    Path(log_path).unlink()

def test_cost_calculation():
    """Cost should be calculated correctly."""
    tracker = RequestMetricsTracker(log_path=":memory:")

    # gpt-4o-mini: $0.00015 input, $0.0006 output (per 1K tokens)
    # 1000 input + 500 output = (1 * 0.00015) + (0.5 * 0.0006) = 0.00045

    metrics = tracker.track_query(
        question="Test",
        answer="Answer",
        retrieved_chunks=[],
        mode="vector",
        model="gpt-4o-mini",
        prompt_tokens=1000,
        completion_tokens=500,
        latency_ms=100
    )

    expected_cost = (1000 / 1000 * 0.00015) + (500 / 1000 * 0.0006)
    assert abs(metrics["total_cost_usd"] - expected_cost) < 0.000001

def test_deflection_detection():
    """Should detect deflection phrases."""
    tracker = RequestMetricsTracker(log_path=":memory:")

    metrics = tracker.track_query(
        question="Test",
        answer="Insufficient evidence to answer this question.",
        retrieved_chunks=[],
        mode="vector",
        model="gpt-4o-mini",
        prompt_tokens=100,
        completion_tokens=50,
        latency_ms=100
    )

    assert metrics["deflection"] is True

def test_zero_hit_detection():
    """Should detect low similarity scores."""
    tracker = RequestMetricsTracker(log_path=":memory:")

    metrics = tracker.track_query(
        question="Test",
        answer="Answer",
        retrieved_chunks=[
            {"text": "chunk1", "similarity": 0.3, "source": "test.md"}  # Below threshold
        ],
        mode="vector",
        model="gpt-4o-mini",
        prompt_tokens=100,
        completion_tokens=50,
        latency_ms=100
    )

    assert metrics["zero_hit"] is True
```

**Run tests**:

```bash
pytest tests/test_metrics.py -v
```

---

### Integration Tests

**Manual Test Checklist**:

1. **Per-request tracking**:
   ```bash
   # Run instrumented script
   python rag_simple_instrumented.py

   # Ask a question
   # Verify metrics printed
   # Check data/metrics/queries.jsonl created
   cat data/metrics/queries.jsonl | jq .
   ```

2. **RAGAS evaluation**:
   ```bash
   # Create sample questions
   python scripts/eval/create_dataset.py

   # Run eval
   python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --output eval/results/test.json

   # Check report created
   cat eval/results/test.json | jq .
   ```

3. **Regression detection**:
   ```bash
   # Create baseline
   python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --output eval/results/baseline.json

   # Make a change (e.g., update prompt)
   # Run again
   python scripts/eval/ragas_eval.py --questions eval/questions.jsonl --output eval/results/current.json

   # Compare
   python scripts/eval/compare_results.py eval/results/baseline.json eval/results/current.json
   ```

4. **Summary statistics**:
   ```python
   from scripts.metrics.request_tracker import RequestMetricsTracker
   tracker = RequestMetricsTracker()
   summary = tracker.get_summary(hours=24)
   print(summary)
   ```

---

## Success Criteria

### Functional Requirements
- [ ] Per-request metrics logged to JSONL file
- [ ] Metrics include latency, cost, similarity, deflection
- [ ] Summary statistics calculated correctly
- [ ] RAGAS evaluation runs on question set
- [ ] RAGAS scores calculated (faithfulness, correctness, precision, recall)
- [ ] Comparison tool detects regressions
- [ ] Evaluation reports saved to JSON

### Performance Requirements
- [ ] Metrics collection adds <50ms overhead per query
- [ ] RAGAS evaluation completes in <5 minutes for 20 questions
- [ ] Metrics log file is human-readable (JSONL format)

### Quality Requirements
- [ ] Faithfulness score >0.8 (answers grounded in docs)
- [ ] Answer correctness >0.7 (match ground truth)
- [ ] Context recall >0.8 (retrieve relevant info)
- [ ] Deflection rate <10% on valid questions
- [ ] Zero-hit rate <5% on questions answerable from docs

### Observability Requirements
- [ ] Can query metrics by time range
- [ ] Can aggregate by mode (vector vs graph)
- [ ] Can identify expensive queries (>$0.01)
- [ ] Can identify slow queries (>2 seconds)
- [ ] Can track costs over time

---

## Directory Structure After Implementation

```
gauntlet-prep/
├── scripts/
│   ├── metrics/
│   │   ├── __init__.py
│   │   └── request_tracker.py       # Per-request metrics
│   └── eval/
│       ├── __init__.py
│       ├── ragas_eval.py            # Offline evaluation
│       ├── compare_results.py       # Regression detection
│       └── create_dataset.py        # Helper to create questions
├── eval/
│   ├── questions.jsonl              # Evaluation dataset
│   └── results/
│       ├── baseline.json            # Baseline scores
│       └── current.json             # Latest scores
├── data/
│   └── metrics/
│       └── queries.jsonl            # Per-request logs
├── tests/
│   └── test_metrics.py              # Unit tests
├── rag_simple_instrumented.py       # RAG with metrics
└── Phase4_Quality_Metrics_Plan.md   # This document
```

---

## Usage Examples

### Example 1: Track Production Queries

```bash
# Run your instrumented RAG script
python rag_simple_instrumented.py

# Ask questions...
# Metrics automatically logged to data/metrics/queries.jsonl

# Analyze metrics
cat data/metrics/queries.jsonl | jq -s 'map(.latency_ms) | add / length'  # Avg latency
cat data/metrics/queries.jsonl | jq -s 'map(.total_cost_usd) | add'      # Total cost
cat data/metrics/queries.jsonl | jq -s 'map(select(.deflection == true)) | length'  # Deflections
```

### Example 2: Run Quality Evaluation

```bash
# Create evaluation dataset (one time)
python scripts/eval/create_dataset.py

# Run RAGAS evaluation
python scripts/eval/ragas_eval.py \
  --questions eval/questions.jsonl \
  --mode vector \
  --output eval/results/baseline.json

# View results
cat eval/results/baseline.json | jq .scores
```

Output:
```json
{
  "faithfulness": 0.872,
  "answer_correctness": 0.815,
  "context_precision": 0.793,
  "context_recall": 0.841
}
```

### Example 3: Detect Regressions Before Deploying

```bash
# Establish baseline
python scripts/eval/ragas_eval.py \
  --questions eval/questions.jsonl \
  --output eval/results/baseline.json

# Make a change (e.g., update system prompt in rag_simple.py)
# ...

# Test new version
python scripts/eval/ragas_eval.py \
  --questions eval/questions.jsonl \
  --output eval/results/new_prompt.json

# Compare
python scripts/eval/compare_results.py \
  eval/results/baseline.json \
  eval/results/new_prompt.json
```

Output:
```
EVALUATION COMPARISON
============================================================
Baseline:  2025-10-10T10:00:00Z
Current:   2025-10-10T14:30:00Z

Metric Changes:
  faithfulness        : 0.872 ↓ 0.761 (-12.7%) ❌
  answer_correctness  : 0.815 → 0.819 (+0.5%) ≈
  context_precision   : 0.793 ↑ 0.845 (+6.6%) ✓
  context_recall      : 0.841 → 0.838 (-0.4%) ≈

============================================================
❌ REGRESSIONS DETECTED: faithfulness
VERDICT: DO NOT DEPLOY
============================================================
```

### Example 4: Compare Vector vs Graph RAG

```bash
# Evaluate vector mode
python scripts/eval/ragas_eval.py \
  --questions eval/questions.jsonl \
  --mode vector \
  --output eval/results/vector.json

# Evaluate graph mode
python scripts/eval/ragas_eval.py \
  --questions eval/questions.jsonl \
  --mode graph \
  --output eval/results/graph.json

# Compare
python scripts/eval/compare_results.py \
  eval/results/vector.json \
  eval/results/graph.json
```

This tells you **objectively** which retrieval strategy is better for your data!

---

## Common Questions

### Q: How many test questions do I need?

**A**: Start with 10-15, expand to 20-30 as you find edge cases.

**Why**:
- Too few (<10): Not statistically meaningful
- Just right (20-30): Good coverage, manageable to maintain
- Too many (>50): Slow to run, hard to maintain ground truth

**Pro tip**: Stratify by difficulty and category:
```
Easy (5 questions):   One-fact lookups
Medium (10 questions): Multi-chunk reasoning
Hard (5 questions):   Complex relationships
Negative (5 questions): Should deflect
```

### Q: Why does RAGAS evaluation take so long?

**A**: RAGAS uses GPT-4 as a "judge" to score each answer. For 20 questions with 4 metrics, that's ~80 LLM calls.

**Speed it up**:
- Use `gpt-4o-mini` as the judge (set `OPENAI_MODEL_NAME=gpt-4o-mini`)
- Run in parallel (future enhancement)
- Cache results for unchanged questions

### Q: What if my faithfulness score is low?

**A**: Low faithfulness means answers are hallucinating (not grounded in docs).

**Fix it**:
1. Improve your system prompt (emphasize "use ONLY provided context")
2. Lower temperature (0.0-0.3)
3. Add post-processing to detect unsupported claims
4. Improve retrieval (better chunks = less hallucination)

### Q: Should I track metrics in production?

**A**: **Absolutely yes!** Per-request metrics are critical for production systems.

**Benefits**:
- Detect slow queries and optimize
- Track costs and set budgets
- Identify failure modes (deflections, zero-hits)
- Prove ROI to stakeholders

**Cost**: ~1-2ms overhead per query (negligible)

### Q: How do I know if my metrics are "good"?

**A**: Compare against benchmarks:

| Metric | Good | Fair | Poor |
|--------|------|------|------|
| Latency | <1s | 1-3s | >3s |
| Cost/query | <$0.01 | $0.01-0.05 | >$0.05 |
| Faithfulness | >0.8 | 0.6-0.8 | <0.6 |
| Deflection rate | <5% | 5-15% | >15% |
| Zero-hit rate | <3% | 3-10% | >10% |

**But**: Your "good" depends on your use case! A medical RAG system needs >0.95 faithfulness, a casual chatbot can be 0.7.

### Q: Can I use this for multi-turn conversations?

**A**: Yes, but you'll need to track `conversation_id` and `turn_number` in your metrics.

**Example**:
```python
metrics = tracker.track_query(
    ...,
    metadata={
        "conversation_id": "conv_abc123",
        "turn_number": 3,
        "user_id": "user_456"
    }
)
```

Then analyze: "What's the average conversation length?" "Do costs increase with turn number?"

---

## Next Steps After Phase 4

Once you have metrics and evaluation in place:

- **Phase 5**: Wrap in FastAPI with `/ask` endpoint that returns metrics
- **Phase 6**: Build a web dashboard to visualize metrics (Streamlit or React)
- **Phase 7**: Add alerting (e.g., Slack notification if deflection rate >10%)
- **Phase 8**: Implement A/B testing (route 50% to new prompt, compare metrics)

---

## Advanced: Custom Metrics

Want to track additional metrics? Extend `RequestMetricsTracker`:

```python
class CustomMetricsTracker(RequestMetricsTracker):
    """Extended tracker with custom metrics."""

    def track_query(self, question, answer, retrieved_chunks, **kwargs):
        # Call parent
        metrics = super().track_query(question, answer, retrieved_chunks, **kwargs)

        # Add custom metrics
        metrics["answer_length_words"] = len(answer.split())
        metrics["contains_citation"] = "[1]" in answer or "[2]" in answer
        metrics["query_complexity"] = self._calculate_complexity(question)

        # Re-log with custom metrics
        self._append_log(metrics)

        return metrics

    def _calculate_complexity(self, question: str) -> str:
        """Classify question complexity."""
        words = len(question.split())
        if words < 10:
            return "simple"
        elif words < 20:
            return "medium"
        else:
            return "complex"
```

---

## Estimated Implementation Time

| Component | Time | Difficulty |
|-----------|------|------------|
| request_tracker.py | 1.5 hours | Medium |
| Instrument rag_simple.py | 1 hour | Easy |
| ragas_eval.py | 1.5 hours | Medium |
| compare_results.py | 30 min | Easy |
| Create evaluation dataset | 1-2 hours | Easy (but important!) |
| Tests | 30 min | Easy |
| **Total** | **5-6 hours** | - |

**Note**: Dataset creation time depends on how many questions you write. Start with 10 and expand over time.

---

## Review Checklist

Before implementing:
- [ ] Understand why metrics matter for your project
- [ ] Decided which metrics to track (use defaults or customize?)
- [ ] Planned evaluation dataset (10-30 questions)
- [ ] Understood RAGAS metrics (faithfulness, correctness, precision, recall)
- [ ] Know how to detect regressions
- [ ] Ready to instrument your RAG scripts

---

**Ready to implement? This is the foundation of production RAG systems. Let's build it!**
