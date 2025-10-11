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