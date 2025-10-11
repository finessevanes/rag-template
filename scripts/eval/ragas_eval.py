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
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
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