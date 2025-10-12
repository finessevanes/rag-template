"""
API routes for RAG system.
"""

import time
from typing import Optional, Literal
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

# Import shared state
from apps.api import state

# Import your RAG functions
from rag_simple_instrumented import retrieve, generate_answer

router = APIRouter()


# Request/Response schemas (Pydantic models)
class AskRequest(BaseModel):
    """Request schema for /ask endpoint."""
    question: str = Field(..., min_length=1, max_length=1000, description="The question to ask")
    mode: Literal["vector", "graph"] = Field(default="vector", description="Retrieval mode")
    k: int = Field(default=5, ge=1, le=20, description="Number of chunks to retrieve")


class Citation(BaseModel):
    """A single citation."""
    source: str
    text: str
    similarity: float


class AskResponse(BaseModel):
    """Response schema for /ask endpoint."""
    answer: str
    citations: list[Citation]
    metrics: dict
    mode: str


class MetricsResponse(BaseModel):
    """Response schema for /metrics endpoint."""
    period_hours: int
    total_queries: int
    avg_latency_ms: float
    p95_latency_ms: float
    total_cost_usd: float
    avg_cost_per_query: float
    deflection_rate: float
    zero_hit_rate: float
    avg_similarity: float
    mode_breakdown: dict


# Endpoints
@router.post("/ask", response_model=AskResponse)
async def ask_question(
    request: AskRequest,
    x_api_key: str = Header(alias="X-API-Key")
):
    """
    Ask a question using RAG.

    **Example request**:
    ```json
    {
      "question": "What do orcas eat?",
      "mode": "vector",
      "k": 5
    }
    ```

    **Example response**:
    ```json
    {
      "answer": "Orcas primarily hunt Chinook salmon...",
      "citations": [
        {"source": "orcas.md", "text": "...", "similarity": 0.89}
      ],
      "metrics": {"latency_ms": 1234, "cost": 0.0043},
      "mode": "vector"
    }
    ```
    """
    start_time = time.time()

    try:
        # Validate mode
        if request.mode == "graph":
            # TODO: Implement GraphRAG retrieval (Phase 2)
            raise HTTPException(
                status_code=501,
                detail="Graph mode not implemented yet. Use mode='vector'."
            )

        # Retrieve chunks
        retrieved, retrieval_ms = retrieve(
            request.question,
            state.index,
            state.chunks,
            state.openai_client,
            k=request.k
        )
        print(f"#### Retrieved {len(retrieved)} chunks ({retrieval_ms:.0f}ms)")

        if not retrieved:
            raise HTTPException(
                status_code=404,
                detail="No relevant documents found for this question."
            )

        # Generate answer
        answer, prompt_tokens, completion_tokens, generation_ms, ttft_ms = generate_answer(
            request.question,
            retrieved,
            state.openai_client
        )

        total_ms = (time.time() - start_time) * 1000

        # Track metrics
        query_metrics = state.metrics_tracker.track_query(
            question=request.question,
            answer=answer,
            retrieved_chunks=retrieved,
            mode=request.mode,
            model="gpt-4o-mini",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=total_ms,
            ttft_ms=ttft_ms,
            metadata={
                "retrieval_ms": round(retrieval_ms, 2),
                "generation_ms": round(generation_ms, 2),
                "api_key": x_api_key[:10] + "..."  # Partial key for tracking
            }
        )

        # Format citations
        citations = [
            Citation(
                source=chunk["source"],
                text=chunk["text"][:200] + "..." if len(chunk["text"]) > 200 else chunk["text"],
                similarity=chunk["similarity"]
            )
            for chunk in retrieved
        ]

        return AskResponse(
            answer=answer,
            citations=citations,
            metrics={
                "latency_ms": round(total_ms, 2),
                "retrieval_ms": round(retrieval_ms, 2),
                "generation_ms": round(generation_ms, 2),
                "ttft_ms": round(ttft_ms, 2) if ttft_ms else None,
                "cost_usd": query_metrics["total_cost_usd"],
                "tokens": {
                    "prompt": prompt_tokens,
                    "completion": completion_tokens,
                    "total": prompt_tokens + completion_tokens
                },
                "similarity": {
                    "mean": query_metrics["similarity_mean"],
                    "min": query_metrics["similarity_min"],
                    "max": query_metrics["similarity_max"]
                },
                "unique_sources": query_metrics["unique_sources"]
            },
            mode=request.mode
        )

    except HTTPException:
        raise  # Re-raise HTTP exceptions
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics(
    hours: int = 24,
    x_api_key: str = Header(alias="X-API-Key")
):
    """
    Get aggregated metrics for the last N hours.

    **Example request**:
    ```
    GET /metrics?hours=24
    X-API-Key: sk_abc123...
    ```

    **Example response**:
    ```json
    {
      "period_hours": 24,
      "total_queries": 342,
      "avg_latency_ms": 1234.5,
      "total_cost_usd": 1.47,
      ...
    }
    ```
    """
    try:
        summary = state.metrics_tracker.get_summary(hours=hours)

        if "error" in summary:
            raise HTTPException(
                status_code=404,
                detail=summary["error"]
            )

        return MetricsResponse(**summary)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch metrics: {str(e)}"
        )


@router.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "message": "RAG API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "ask": "POST /ask",
            "metrics": "GET /metrics",
            "health": "GET /health"
        }
    }