import time
from typing import Dict
from datetime import datetime
import json
from pathlib import Path

class MetricsTracker:
    """Track pipeline performance metrics."""

    def __init__(self):
        self.start_time = time.time()
        self.run_id = f"run_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        self.metrics = {
            "run_id": self.run_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "docs_processed": 0,
            "docs_skipped": 0,
            "chunks_created": 0,
            "embedding_tokens": 0,
            "failures": 0,
            "errors": []
        }

    def add_file(self, chunk_count: int, token_count: int):
        """Record metrics for a processed file."""
        self.metrics["docs_processed"] += 1
        self.metrics["chunks_created"] += chunk_count
        self.metrics["embedding_tokens"] += token_count

    def add_failure(self, file_path: str, error: str):
        """Record a processing failure."""
        self.metrics["failures"] += 1
        self.metrics["errors"].append({
            "file": file_path,
            "error": error,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        })

    def skip_file(self):
        """Record a skipped (unchanged) file."""
        self.metrics["docs_skipped"] += 1

    def finalize(self, index_path: str) -> Dict:
        """Calculate final metrics."""
        duration = time.time() - self.start_time

        self.metrics["duration_seconds"] = round(duration, 2)

        # Calculate throughput
        if duration > 0:
            self.metrics["chunks_per_minute"] = round(
                (self.metrics["chunks_created"] / duration) * 60, 1
            )

        # Estimate cost (text-embedding-3-small: $0.00002 per 1K tokens)
        self.metrics["estimated_cost_usd"] = round(
            (self.metrics["embedding_tokens"] / 1000) * 0.00002, 6
        )

        # Calculate failure rate
        total = self.metrics["docs_processed"] + self.metrics["failures"]
        if total > 0:
            self.metrics["failure_rate"] = round(
                self.metrics["failures"] / total, 3
            )

        # Index size
        if Path(index_path).exists():
            self.metrics["index_size_mb"] = round(
                Path(index_path).stat().st_size / (1024 * 1024), 2
            )

        self.metrics["freshness_seconds"] = 0  # Just ran

        return self.metrics

    def save(self, output_path: str = "data/processed/metrics.json"):
        """Append metrics to log file."""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # Append to log
        with open(output_path, 'a') as f:
            f.write(json.dumps(self.metrics) + "\n")

        print(f"\n📊 Metrics saved to {output_path}")
        self.print_summary()

    def print_summary(self):
        """Print human-readable summary."""
        print("\n" + "="*60)
        print("PIPELINE RUN SUMMARY")
        print("="*60)
        print(f"Run ID:           {self.metrics['run_id']}")
        print(f"Duration:         {self.metrics['duration_seconds']}s")
        print(f"Docs processed:   {self.metrics['docs_processed']}")
        print(f"Docs skipped:     {self.metrics['docs_skipped']}")
        print(f"Chunks created:   {self.metrics['chunks_created']}")
        print(f"Throughput:       {self.metrics.get('chunks_per_minute', 0)} chunks/min")
        print(f"Embedding tokens: {self.metrics['embedding_tokens']:,}")
        print(f"Est. cost:        ${self.metrics.get('estimated_cost_usd', 0)}")
        print(f"Failures:         {self.metrics['failures']}")
        print(f"Failure rate:     {self.metrics.get('failure_rate', 0)*100}%")
        print(f"Index size:       {self.metrics.get('index_size_mb', 0)} MB")
        print("="*60 + "\n")