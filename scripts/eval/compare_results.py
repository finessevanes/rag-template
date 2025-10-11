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