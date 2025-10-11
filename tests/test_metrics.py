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