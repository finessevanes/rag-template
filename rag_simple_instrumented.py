#!/usr/bin/env python3
"""
RAG simple script with metrics tracking.
"""

import os
import sys
import time
from pathlib import Path
from typing import List, Dict

sys.path.insert(0, str(Path(__file__).parent))

from scripts.metrics.request_tracker import RequestMetricsTracker
import json
import numpy as np
import faiss
from openai import OpenAI
from dotenv import load_dotenv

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