#!/usr/bin/env python3
"""
Production pipeline for RAG data processing.

Usage:
    python scripts/pipeline/run.py
    python scripts/pipeline/run.py --force  # Reprocess everything
"""

import os
import sys
import argparse
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from scripts.pipeline.file_scanner import scan_directory, hash_file
from scripts.pipeline.manifest import ManifestManager
from scripts.pipeline.metrics import MetricsTracker
from scripts.pipeline.processor import DocumentProcessor

# Configuration
DATA_RAW = "data/raw"
DATA_PROCESSED = "data/processed"
CHUNKS_PATH = f"{DATA_PROCESSED}/chunks.jsonl"
INDEX_PATH = "faiss.index"
MANIFEST_PATH = f"{DATA_PROCESSED}/manifest.json"
METRICS_PATH = f"{DATA_PROCESSED}/metrics.json"

def main(force_rebuild: bool = False):
    """Run the pipeline."""
    print("\n🚀 Starting pipeline...\n")

    # Initialize components
    metrics = MetricsTracker()
    manifest = ManifestManager(MANIFEST_PATH)
    processor = DocumentProcessor()

    # Step 1: Scan current files
    print("📁 Scanning data/raw directory...")
    current_files = scan_directory(DATA_RAW)
    print(f"   Found {len(current_files)} files\n")

    # Step 2: Compute diff (what changed?)
    if force_rebuild:
        print("⚠️  Force rebuild: processing all files\n")
        to_process = current_files
        metrics.metrics["docs_skipped"] = 0
    else:
        print("🔍 Computing diff with previous run...")
        new, changed, unchanged, deleted = manifest.compute_diff(current_files)

        print(f"   New:       {len(new)}")
        print(f"   Changed:   {len(changed)}")
        print(f"   Unchanged: {len(unchanged)}")
        print(f"   Deleted:   {len(deleted)}\n")

        to_process = new + changed
        metrics.metrics["docs_skipped"] = len(unchanged)

        # Handle deleted files
        if deleted:
            print("🗑️  Removing chunks from deleted files...")
            processor.remove_deleted_files(deleted, CHUNKS_PATH)

    # Step 3: Process changed files
    if not to_process:
        print("✅ No changes detected. Pipeline up to date.\n")
        metrics.finalize(INDEX_PATH)
        metrics.save(METRICS_PATH)
        return

    print(f"⚙️  Processing {len(to_process)} file(s)...\n")

    for file_info in to_process:
        try:
            chunks, tokens = processor.process_file(
                file_info["path"],
                file_info["hash"]
            )

            manifest.update(
                file_path=file_info["path"],
                file_hash=file_info["hash"],
                chunk_count=len(chunks),
                status="success"
            )

            metrics.add_file(len(chunks), tokens)
            print(f"   ✓ {file_info['path']} ({len(chunks)} chunks)")

        except Exception as e:
            print(f"   ✗ {file_info['path']}: {str(e)}")
            metrics.add_failure(file_info["path"], str(e))
            manifest.update(
                file_path=file_info["path"],
                file_hash=file_info["hash"],
                chunk_count=0,
                status="failed"
            )

    # Step 4: Rebuild index
    print("\n🔨 Building FAISS index...")
    processor.build_index(CHUNKS_PATH, INDEX_PATH)
    print(f"   ✓ Index written to {INDEX_PATH}\n")

    # Step 5: Save state
    manifest.save()
    print(f"✅ Manifest saved to {MANIFEST_PATH}")

    # Step 6: Save metrics
    metrics.finalize(INDEX_PATH)
    metrics.save(METRICS_PATH)

    print("🎉 Pipeline complete!\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run RAG data pipeline")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force reprocess all files (ignore manifest)"
    )
    args = parser.parse_args()

    # Verify OpenAI key
    if not os.environ.get("OPENAI_API_KEY"):
        print("❌ Error: OPENAI_API_KEY not set")
        sys.exit(1)

    main(force_rebuild=args.force)