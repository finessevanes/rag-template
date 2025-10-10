# Phase 3: Data Pipeline Engineering + Reliability - Implementation Plan

**Audience**: Developers implementing the production-grade data pipeline
**Prerequisites**: Completed Phase 1 (RAG) and Phase 2 (GraphRAG)
**Time estimate**: 4-6 hours for full implementation + testing

---

## Table of Contents
1. [Architecture Overview](#architecture-overview)
2. [Core Concepts](#core-concepts)
3. [Implementation Components](#implementation-components)
4. [Testing Strategy](#testing-strategy)
5. [Success Criteria](#success-criteria)

---

## Architecture Overview

### Current State (Phase 1-2)
```
User runs rag_simple.py
  ↓
Script checks if chunks.jsonl exists
  ↓ (if not)
Script processes ALL docs in data/raw
  ↓
Script embeds ALL chunks
  ↓
FAISS index created
```

**Problems:**
- No tracking of what changed
- Re-processes everything every time
- No metrics on performance or cost
- Failures leave corrupted state
- No audit trail

### Target State (Phase 3)
```
User runs scripts/pipeline/run.py
  ↓
Pipeline loads manifest.json (what was processed before)
  ↓
Pipeline hashes each file in data/raw
  ↓
Pipeline identifies: new, changed, unchanged, deleted files
  ↓
Pipeline processes ONLY new/changed docs
  ↓
Pipeline tracks metrics (time, tokens, failures)
  ↓
Pipeline writes: chunks.jsonl, faiss.index, manifest.json, metrics.json
```

**Benefits:**
- Incremental updates (fast!)
- Cost tracking
- Failure recovery
- Audit trail
- Production-ready observability

---

## Core Concepts

### 1. Content Hashing (Idempotency)

**What**: Create a unique fingerprint (hash) for each source file's content.

**Why**: Detect if a file changed without reading/comparing entire files.

**How**:
```python
import hashlib

def hash_file(file_path: str) -> str:
    """Create SHA256 hash of file content."""
    sha256 = hashlib.sha256()
    with open(file_path, 'rb') as f:
        # Read in chunks to handle large files
        for chunk in iter(lambda: f.read(8192), b''):
            sha256.update(chunk)
    return sha256.hexdigest()
```

**Example**:
- `data/raw/orcas.md` content: "Orcas are apex predators..."
- Hash: `a3f5b8c...` (64 characters)
- If you edit the file, hash changes → pipeline knows to reprocess
- If you don't edit, hash stays same → pipeline skips it

### 2. Manifest (State Tracking)

**What**: A JSON file recording what the pipeline processed and when.

**Why**: The pipeline needs "memory" of previous runs to make smart decisions.

**Structure**:
```json
{
  "pipeline_version": "1.0.0",
  "last_run": "2025-10-10T14:30:00Z",
  "files": {
    "data/raw/orcas.md": {
      "hash": "a3f5b8c9d2e1f4a7...",
      "size_bytes": 15234,
      "last_processed": "2025-10-10T14:30:00Z",
      "chunk_count": 5,
      "status": "success"
    },
    "data/raw/migration.txt": {
      "hash": "f4e3d2c1b0a9f8e7...",
      "size_bytes": 8921,
      "last_processed": "2025-10-10T14:30:00Z",
      "chunk_count": 3,
      "status": "success"
    }
  },
  "totals": {
    "files_processed": 2,
    "total_chunks": 8,
    "total_vectors": 8
  }
}
```

**Where**: `data/processed/manifest.json`

**Usage**:
```python
# On next run:
# 1. Load manifest
# 2. Hash current files
# 3. Compare:
#    - Same hash → skip (already processed)
#    - Different hash → reprocess (changed)
#    - Not in manifest → new file (process)
#    - In manifest but not on disk → deleted (remove chunks)
```

### 3. Metrics Collection

**What**: Measure pipeline performance and costs in real-time.

**Why**: Production systems need observability - you can't improve what you don't measure.

**Metrics to Track**:

| Metric | Type | Purpose | Example Value |
|--------|------|---------|---------------|
| `duration_seconds` | float | Total pipeline runtime | 45.3 |
| `docs_processed` | int | Files processed this run | 12 |
| `chunks_created` | int | New chunks generated | 47 |
| `chunks_per_minute` | float | Throughput rate | 62.1 |
| `embedding_tokens` | int | Tokens sent to OpenAI | 15,420 |
| `estimated_cost_usd` | float | API cost estimate | 0.0023 |
| `failures` | int | Files that errored | 0 |
| `failure_rate` | float | % failed | 0.0 |
| `index_size_mb` | float | FAISS index file size | 2.4 |

**Structure**:
```json
{
  "run_id": "run_20251010_143000",
  "timestamp": "2025-10-10T14:30:00Z",
  "duration_seconds": 45.3,
  "docs_processed": 12,
  "docs_skipped": 88,
  "chunks_created": 47,
  "chunks_per_minute": 62.1,
  "embedding_tokens": 15420,
  "estimated_cost_usd": 0.0023,
  "failures": 0,
  "failure_rate": 0.0,
  "index_size_mb": 2.4,
  "freshness_seconds": 0
}
```

**Where**: `data/processed/metrics.json` (append-only log)

### 4. Idempotency Contract

**Definition**: Running the pipeline multiple times with same inputs produces same outputs without side effects.

**Why**: Safe to retry, safe to run on schedule (cron), no risk of duplicates.

**Implementation Rules**:
1. **Chunk IDs must be deterministic**: `{file_path}:::{chunk_index}`
2. **Unchanged files must be skipped**: Check hash before processing
3. **Partial failures must not corrupt state**: Write to temp files, atomic rename
4. **Rerunning must produce identical results**: No random UUIDs, no timestamps in chunk IDs

**Example**:
```python
# BAD: Non-deterministic chunk ID
chunk_id = f"{uuid.uuid4()}:::{i}"  # Different every run!

# GOOD: Deterministic chunk ID
chunk_id = f"{file_path}:::{i}"  # Same for same file/position
```

---

## Setup: Python Package Structure

**IMPORTANT**: Before implementing any components, you must create `__init__.py` files to make directories importable as Python packages.

### Step 1: Create Package Structure

Create empty `__init__.py` files in these directories:

```bash
# Create __init__.py files
touch scripts/__init__.py
touch scripts/pipeline/__init__.py
touch tests/__init__.py
```

**Why this is necessary**:
- Python requires `__init__.py` files to treat directories as packages
- Without these files, imports like `from scripts.pipeline.file_scanner import hash_file` will fail with `ModuleNotFoundError`
- The tests won't be able to import the pipeline modules

**Verification**:
```bash
# Test that imports work
python -c "from scripts.pipeline import file_scanner; print('✓ Package structure is correct')"
```

If you see an import error, double-check that all `__init__.py` files exist.

---

## Implementation Components

### Component 1: File Discovery & Hashing

**File**: `scripts/pipeline/file_scanner.py`

**Purpose**: Find all source docs and compute their hashes.

**Key Functions**:

```python
from pathlib import Path
import hashlib
from typing import List, Dict

def scan_directory(data_dir: str) -> List[Dict]:
    """
    Scan directory for processable files.

    Args:
        data_dir: Path to data/raw directory

    Returns:
        List of dicts with file metadata

    Example:
        [
            {
                "path": "data/raw/orcas.md",
                "hash": "a3f5b8c9...",
                "size_bytes": 15234,
                "extension": ".md"
            },
            ...
        ]
    """
    files = []
    extensions = [".txt", ".md", ".mdx", ".pdf"]  # PDF support included

    for path in Path(data_dir).rglob("*"):
        if path.is_file() and path.suffix in extensions:
            files.append({
                "path": str(path),
                "hash": hash_file(str(path)),
                "size_bytes": path.stat().st_size,
                "extension": path.suffix
            })

    return files

def hash_file(file_path: str) -> str:
    """Generate SHA256 hash of file content."""
    sha256 = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            sha256.update(chunk)
    return sha256.hexdigest()
```

**Why this matters**: This is the foundation of idempotency. Accurate hashing = accurate change detection.

---

### Component 2: Manifest Manager

**File**: `scripts/pipeline/manifest.py`

**Purpose**: Load, compare, and save pipeline state.

**Key Functions**:

```python
from pathlib import Path
import json
from typing import Dict, List, Tuple
from datetime import datetime

class ManifestManager:
    """Manages pipeline state across runs."""

    def __init__(self, manifest_path: str = "data/processed/manifest.json"):
        self.manifest_path = manifest_path
        self.manifest = self.load()

    def load(self) -> Dict:
        """Load existing manifest or create empty one."""
        if Path(self.manifest_path).exists():
            with open(self.manifest_path, 'r') as f:
                return json.load(f)
        return {
            "pipeline_version": "1.0.0",
            "last_run": None,
            "files": {},
            "totals": {
                "files_processed": 0,
                "total_chunks": 0,
                "total_vectors": 0
            }
        }

    def compute_diff(self, current_files: List[Dict]) -> Tuple[List, List, List, List]:
        """
        Compare current files with manifest to find changes.

        Args:
            current_files: List from scan_directory()

        Returns:
            (new_files, changed_files, unchanged_files, deleted_files)
        """
        current_map = {f["path"]: f for f in current_files}
        manifest_paths = set(self.manifest["files"].keys())
        current_paths = set(current_map.keys())

        new = []
        changed = []
        unchanged = []
        deleted = list(manifest_paths - current_paths)

        for path, file_info in current_map.items():
            if path not in manifest_paths:
                new.append(file_info)
            elif self.manifest["files"][path]["hash"] != file_info["hash"]:
                changed.append(file_info)
            else:
                unchanged.append(file_info)

        return new, changed, unchanged, deleted

    def update(self, file_path: str, file_hash: str, chunk_count: int, status: str):
        """Update manifest entry for a processed file."""
        self.manifest["files"][file_path] = {
            "hash": file_hash,
            "last_processed": datetime.utcnow().isoformat() + "Z",
            "chunk_count": chunk_count,
            "status": status
        }

    def save(self):
        """Write manifest to disk."""
        self.manifest["last_run"] = datetime.utcnow().isoformat() + "Z"
        Path(self.manifest_path).parent.mkdir(parents=True, exist_ok=True)

        # Atomic write: write to temp, then rename
        temp_path = f"{self.manifest_path}.tmp"
        with open(temp_path, 'w') as f:
            json.dump(self.manifest, f, indent=2)
        Path(temp_path).rename(self.manifest_path)
```

**Why atomic writes**: If the process crashes mid-write, you don't corrupt the manifest. The rename operation is atomic on most filesystems.

---

### Component 3: Metrics Tracker

**File**: `scripts/pipeline/metrics.py`

**Purpose**: Collect and log performance metrics.

**Key Functions**:

```python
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
```

**Why separate metrics**: Decouples measurement from business logic. Easy to add new metrics without touching core pipeline code.

---

### Component 4: Main Pipeline Runner

**File**: `scripts/pipeline/run.py`

**Purpose**: Orchestrate the entire pipeline.

**Architecture**:
```
┌─────────────────────────────────────────────────────────────┐
│                    Pipeline Runner                          │
└─────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Scanner   │    │  Manifest   │    │   Metrics   │
│  (discover) │    │ (diff/save) │    │   (track)   │
└─────────────┘    └─────────────┘    └─────────────┘
        │                   │                   │
        └───────────────────┼───────────────────┘
                            ▼
                ┌───────────────────────┐
                │   Process Changed     │
                │   Files Only          │
                └───────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
   ┌─────────┐        ┌─────────┐        ┌─────────┐
   │  Chunk  │   →    │  Embed  │   →    │  Index  │
   └─────────┘        └─────────┘        └─────────┘
```

**Key Flow**:

```python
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
```

**Why this structure**:
- Clear separation of concerns (scanner, manifest, metrics, processor)
- Easy to test each component independently
- Force flag for debugging/recovery
- Graceful error handling with state preservation

---

### Component 5: Document Processor

**File**: `scripts/pipeline/processor.py`

**Purpose**: Actually chunk, embed, and index documents (including PDFs).

**Dependencies**:
```bash
pip install pypdf  # For PDF extraction
```

**Key Functions**:

```python
import json
from pathlib import Path
from typing import List, Tuple, Dict
import numpy as np
import faiss
from openai import OpenAI
import tiktoken
from pypdf import PdfReader  # PDF support

class DocumentProcessor:
    """Process documents: chunk, embed, index."""

    def __init__(self):
        self.client = OpenAI()
        self.encoder = tiktoken.encoding_for_model("text-embedding-3-small")
        self.model_emb = "text-embedding-3-small"
        self.chunk_chars = 3000
        self.overlap_chars = 600

    def process_file(self, file_path: str, file_hash: str) -> Tuple[List[Dict], int]:
        """
        Process a single file: read, chunk, count tokens.

        Supports: .txt, .md, .mdx, .pdf

        Args:
            file_path: Path to source file
            file_hash: SHA256 hash of file (for tracking)

        Returns:
            (chunks, total_tokens)
        """
        # Extract text based on file type
        if file_path.endswith('.pdf'):
            text = self._extract_pdf_text(file_path)
        else:
            # Text files (.txt, .md, .mdx)
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()

        # Chunk
        raw_chunks = self._chunk_text(text)

        # Create structured chunks
        chunks = []
        total_tokens = 0

        for i, chunk_text in enumerate(raw_chunks):
            tokens = len(self.encoder.encode(chunk_text))
            total_tokens += tokens

            chunks.append({
                "id": f"{file_path}:::{i}",
                "source": file_path,
                "text": chunk_text,
                "file_hash": file_hash,
                "chunk_index": i,
                "tokens": tokens
            })

        # Append to chunks file
        self._append_chunks(chunks)

        return chunks, total_tokens

    def _extract_pdf_text(self, pdf_path: str) -> str:
        """
        Extract text from PDF file.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Extracted text content

        Raises:
            ValueError: If PDF is encrypted or extraction fails
        """
        try:
            reader = PdfReader(pdf_path)

            # Check if encrypted
            if reader.is_encrypted:
                try:
                    reader.decrypt('')  # Try empty password
                except:
                    raise ValueError(f"PDF is password-protected: {pdf_path}")

            # Extract text from all pages with page markers
            text_parts = []
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                # Add page marker for better citations
                text_parts.append(f"[Page {i+1}]\n{page_text}")

            full_text = "\n\n".join(text_parts)

            if not full_text.strip():
                raise ValueError(f"No text extracted from PDF: {pdf_path}")

            return full_text

        except Exception as e:
            raise ValueError(f"Failed to extract PDF text from {pdf_path}: {str(e)}")

    def _chunk_text(self, text: str) -> List[str]:
        """Split text into overlapping chunks."""
        chunks = []
        i = 0
        step = max(1, self.chunk_chars - self.overlap_chars)

        while i < len(text):
            chunks.append(text[i:i+self.chunk_chars])
            i += step

        return chunks

    def _append_chunks(self, chunks: List[Dict]):
        """Append chunks to JSONL file."""
        Path("data/processed").mkdir(parents=True, exist_ok=True)

        with open("data/processed/chunks.jsonl", 'a', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(json.dumps(chunk) + "\n")

    def remove_deleted_files(self, deleted_paths: List[str], chunks_path: str):
        """
        Remove chunks from deleted files.

        Strategy: Read all chunks, filter out deleted, rewrite file.
        """
        if not Path(chunks_path).exists():
            return

        # Load all chunks
        kept_chunks = []
        with open(chunks_path, 'r', encoding='utf-8') as f:
            for line in f:
                chunk = json.loads(line)
                if chunk["source"] not in deleted_paths:
                    kept_chunks.append(chunk)

        # Rewrite file
        with open(chunks_path, 'w', encoding='utf-8') as f:
            for chunk in kept_chunks:
                f.write(json.dumps(chunk) + "\n")

        print(f"   Removed {len(deleted_paths)} file(s) from chunks")

    def build_index(self, chunks_path: str, index_path: str):
        """
        Build FAISS index from chunks.

        Args:
            chunks_path: Path to chunks.jsonl
            index_path: Where to save FAISS index
        """
        # Load chunks
        chunks = []
        with open(chunks_path, 'r', encoding='utf-8') as f:
            for line in f:
                chunks.append(json.loads(line))

        if not chunks:
            print("   ⚠️  No chunks to index")
            return

        # Embed in batches
        vectors = []
        batch_size = 64

        for i in range(0, len(chunks), batch_size):
            batch = [c["text"] for c in chunks[i:i+batch_size]]
            batch_vecs = self._embed_texts(batch)
            vectors.extend(batch_vecs)

        # Build FAISS index
        mat = np.vstack(vectors)
        faiss.normalize_L2(mat)

        index = faiss.IndexFlatIP(mat.shape[1])
        index.add(mat)

        # Save
        faiss.write_index(index, index_path)
        print(f"   Indexed {index.ntotal} vectors")

    def _embed_texts(self, texts: List[str]) -> List[np.ndarray]:
        """Get embeddings from OpenAI."""
        response = self.client.embeddings.create(
            model=self.model_emb,
            input=texts
        )
        return [np.array(d.embedding, dtype='float32') for d in response.data]
```

**Why page markers**: The `[Page N]` markers help with citations - when answering questions, you can cite specific pages from the PDF.

**Why token counting**: Track costs accurately. OpenAI charges per token, not per character.

---

## Testing Strategy

### Unit Tests

**File**: `tests/test_pipeline.py`

```python
import pytest
from scripts.pipeline.file_scanner import hash_file, scan_directory
from scripts.pipeline.manifest import ManifestManager
import tempfile
from pathlib import Path

def test_hash_consistency():
    """Same file content should produce same hash."""
    with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
        f.write("test content")
        path = f.name

    hash1 = hash_file(path)
    hash2 = hash_file(path)

    assert hash1 == hash2
    Path(path).unlink()

def test_manifest_diff_new_file():
    """Manifest should detect new files."""
    manifest = ManifestManager(":memory:")

    current_files = [
        {"path": "new.txt", "hash": "abc123", "size_bytes": 100}
    ]

    new, changed, unchanged, deleted = manifest.compute_diff(current_files)

    assert len(new) == 1
    assert new[0]["path"] == "new.txt"
    assert len(changed) == 0
    assert len(unchanged) == 0

def test_manifest_diff_changed_file():
    """Manifest should detect changed files."""
    manifest = ManifestManager(":memory:")
    manifest.manifest["files"]["test.txt"] = {
        "hash": "old_hash",
        "chunk_count": 5
    }

    current_files = [
        {"path": "test.txt", "hash": "new_hash", "size_bytes": 100}
    ]

    new, changed, unchanged, deleted = manifest.compute_diff(current_files)

    assert len(changed) == 1
    assert changed[0]["path"] == "test.txt"

def test_chunk_determinism():
    """Same input should produce same chunks."""
    from scripts.pipeline.processor import DocumentProcessor

    proc = DocumentProcessor()
    text = "A" * 10000

    chunks1 = proc._chunk_text(text)
    chunks2 = proc._chunk_text(text)

    assert chunks1 == chunks2
```

**Run tests**:
```bash
pip install pytest
pytest tests/test_pipeline.py -v
```

**Important**: If you encounter `ModuleNotFoundError: No module named 'scripts'`, ensure you've created the `__init__.py` files as described in the [Setup: Python Package Structure](#setup-python-package-structure) section.

### Integration Tests

**Manual test checklist**:

1. **Fresh build**:
   ```bash
   rm -rf data/processed faiss.index
   python scripts/pipeline/run.py
   # Should process all files
   ```

2. **Idempotency**:
   ```bash
   python scripts/pipeline/run.py
   # Should skip all files (no changes)
   ```

3. **New file**:
   ```bash
   echo "New content" > data/raw/new.txt
   python scripts/pipeline/run.py
   # Should process only new.txt
   ```

4. **Changed file**:
   ```bash
   echo "Updated content" >> data/raw/existing.txt
   python scripts/pipeline/run.py
   # Should process only existing.txt
   ```

5. **Deleted file**:
   ```bash
   rm data/raw/old.txt
   python scripts/pipeline/run.py
   # Should remove chunks for old.txt
   ```

6. **Force rebuild**:
   ```bash
   python scripts/pipeline/run.py --force
   # Should process all files
   ```

---

## Success Criteria

### Functional Requirements
- [ ] Pipeline processes all files in `data/raw`
- [ ] Pipeline skips unchanged files (idempotency)
- [ ] Pipeline detects and processes new files
- [ ] Pipeline detects and processes changed files
- [ ] Pipeline removes chunks from deleted files
- [ ] Pipeline generates valid `chunks.jsonl`
- [ ] Pipeline generates valid `faiss.index`
- [ ] Pipeline writes `manifest.json` with correct structure
- [ ] Pipeline appends to `metrics.json` after each run
- [ ] `--force` flag rebuilds everything

### Performance Requirements
- [ ] Pipeline processes 100 files in < 5 minutes
- [ ] Pipeline skips 1000 unchanged files in < 5 seconds
- [ ] Incremental updates are 10x faster than full rebuild

### Reliability Requirements
- [ ] Pipeline recovers gracefully from embedding API errors
- [ ] Pipeline doesn't corrupt state on mid-run failure
- [ ] Manifest uses atomic writes (no partial writes)
- [ ] Pipeline reports all failures in metrics

### Observability Requirements
- [ ] Metrics include duration, throughput, cost
- [ ] Metrics file is valid JSONL (one JSON object per line)
- [ ] Pipeline prints human-readable summary
- [ ] Pipeline logs which files were processed/skipped

---

## Directory Structure After Implementation

```
gauntlet-prep/
├── scripts/
│   ├── __init__.py             # Makes scripts a package
│   └── pipeline/
│       ├── __init__.py         # Makes pipeline a package
│       ├── run.py              # Main orchestrator
│       ├── file_scanner.py     # File discovery & hashing
│       ├── manifest.py         # State management
│       ├── metrics.py          # Performance tracking
│       └── processor.py        # Chunking, embedding, indexing
├── tests/
│   ├── __init__.py             # Makes tests a package
│   └── test_pipeline.py        # Unit tests
├── data/
│   ├── raw/                    # Source docs (input)
│   └── processed/              # Generated (output)
│       ├── chunks.jsonl        # All chunks
│       ├── manifest.json       # Pipeline state
│       └── metrics.json        # Performance log (JSONL)
├── faiss.index                 # Vector index
└── Phase3_Pipeline_Plan.md     # This document
```

---

## Usage Examples

### Basic Usage
```bash
# First run (builds everything)
python scripts/pipeline/run.py

# Output:
# 🚀 Starting pipeline...
# 📁 Scanning data/raw directory...
#    Found 25 files
# 🔍 Computing diff with previous run...
#    New:       25
#    Changed:   0
#    Unchanged: 0
#    Deleted:   0
# ⚙️  Processing 25 file(s)...
#    ✓ data/raw/orcas.md (5 chunks)
#    ✓ data/raw/migration.txt (3 chunks)
#    ... (23 more)
# 🔨 Building FAISS index...
#    ✓ Index written to faiss.index
# ✅ Manifest saved to data/processed/manifest.json
# 📊 Metrics saved to data/processed/metrics.json
# ============================================================
# PIPELINE RUN SUMMARY
# ============================================================
# Duration:         45.3s
# Docs processed:   25
# Docs skipped:     0
# Chunks created:   127
# Throughput:       168.2 chunks/min
# Embedding tokens: 52,341
# Est. cost:        $0.001047
# Failures:         0
# ============================================================
```

### Incremental Update
```bash
# Add new file
echo "New research on orca communication" > data/raw/communication.txt

# Run pipeline
python scripts/pipeline/run.py

# Output:
# 🚀 Starting pipeline...
# 📁 Scanning data/raw directory...
#    Found 26 files
# 🔍 Computing diff with previous run...
#    New:       1
#    Changed:   0
#    Unchanged: 25
#    Deleted:   0
# ⚙️  Processing 1 file(s)...
#    ✓ data/raw/communication.txt (2 chunks)
# 🔨 Building FAISS index...
#    ✓ Index written to faiss.index
# Duration: 3.2s  (vs 45.3s for full rebuild!)
```

### Force Rebuild (Recovery)
```bash
# Something went wrong, rebuild everything
python scripts/pipeline/run.py --force

# All files are reprocessed regardless of manifest
```

---

## FAQ

### Q: What happens if the pipeline crashes mid-run?
**A**: The manifest uses atomic writes (write to temp, then rename). If the process crashes:
- Manifest from previous successful run is preserved
- Next run will detect changed files again and reprocess
- Partial `chunks.jsonl` can be deleted and rebuilt

### Q: Why JSONL instead of a database for chunks?
**A**:
- Simplicity: No DB setup, just append to file
- Portability: Easy to inspect, grep, backup
- Good enough: <100k chunks perform fine
- Upgrade path: Phase 5 can move to pgvector without changing pipeline logic

### Q: How do I debug "file X keeps getting reprocessed"?
**A**:
1. Check the hash in manifest: `cat data/processed/manifest.json | grep -A5 "filename"`
2. Compute current hash: `python -c "from scripts.pipeline.file_scanner import hash_file; print(hash_file('path'))"`
3. If hashes differ but you didn't edit: file encoding issue or hidden characters

### Q: Can I run this on a schedule?
**A**: Yes! Add to cron:
```bash
# Run pipeline every day at 2am
0 2 * * * cd /path/to/gauntlet-prep && /path/to/.venv/bin/python scripts/pipeline/run.py >> logs/pipeline.log 2>&1
```

### Q: What if OpenAI API fails during embedding?
**A**: Current implementation will:
1. Log the error to metrics
2. Mark file as "failed" in manifest
3. Continue with other files
4. Print failure summary at end

**Enhancement (optional)**: Add retry logic with exponential backoff.

### Q: How do I view metrics history?
**A**:
```bash
# All runs
cat data/processed/metrics.json | jq .

# Latest run
tail -1 data/processed/metrics.json | jq .

# Cost over time
cat data/processed/metrics.json | jq -r '[.timestamp, .estimated_cost_usd] | @tsv'

# Average throughput
cat data/processed/metrics.json | jq -s 'map(.chunks_per_minute) | add / length'
```

---

## Next Steps After Phase 3

Once this pipeline is stable:
- **Phase 4**: Add RAGAS eval for quality metrics
- **Phase 5**: Wrap in FastAPI (`POST /ask` endpoint)
- **Phase 6**: Multi-tenancy (add `tenant_id` to chunks)
- **Phase 7**: Switch from FAISS to pgvector for durability

---

## PDF Support Details

### What's Included

The pipeline supports PDFs out of the box using `pypdf`:
- ✓ Text extraction from all pages
- ✓ Page markers for citations (`[Page N]`)
- ✓ Encrypted PDF detection (graceful failure)
- ✓ Same chunking/embedding flow as text files
- ✓ PDF-specific error handling

### Common PDF Issues & Solutions

| Issue | Symptom | Solution |
|-------|---------|----------|
| **Password-protected** | "PDF is password-protected" error | User must decrypt PDF first, or implement password handling |
| **Scanned images** | Empty text extraction | PDF contains images, not text - would need OCR (out of scope) |
| **Poor layout** | Garbled text order | Multi-column PDFs may extract text incorrectly - manual review needed |
| **Large file** | Slow processing/high costs | Add size limits (see optional enhancements below) |
| **Corrupted PDF** | Extraction crash | Caught as ValueError, logged in metrics |

### Optional Enhancements

**1. Add size/page limits** (Recommended for production):

```python
def process_file(self, file_path: str, file_hash: str) -> Tuple[List[Dict], int]:
    """Process file with size limits."""

    # Check file size
    file_size_mb = Path(file_path).stat().st_size / (1024 * 1024)
    if file_size_mb > 10:
        raise ValueError(f"File too large: {file_size_mb:.1f}MB (limit: 10MB)")

    # For PDFs, check page count
    if file_path.endswith('.pdf'):
        reader = PdfReader(file_path)
        if len(reader.pages) > 50:
            raise ValueError(f"PDF too long: {len(reader.pages)} pages (limit: 50)")

    # ... rest of processing ...
```

**2. Track PDF-specific metrics**:

Add to `MetricsTracker`:
```python
self.metrics = {
    # ... existing metrics ...
    "pdfs_processed": 0,
    "total_pdf_pages": 0,
}

def add_pdf_file(self, chunk_count: int, token_count: int, page_count: int):
    """Record PDF processing."""
    self.add_file(chunk_count, token_count)
    self.metrics["pdfs_processed"] += 1
    self.metrics["total_pdf_pages"] += page_count
```

**3. OCR for scanned PDFs** (Advanced - only if needed):

If you have scanned PDFs (images, not text), you'd need OCR. This is **optional** and adds significant complexity:

```bash
# Additional dependencies
pip install pytesseract pillow pdf2image
# System dependency: brew install tesseract (mac) or apt install tesseract-ocr (linux)
```

Then modify `_extract_pdf_text()` to fall back to OCR if no text found. **Not recommended** unless you have many scanned PDFs - OCR is slow (5-10s per page).

### Testing PDF Support

```bash
# 1. Add a PDF to data/raw
cp ~/Documents/research.pdf data/raw/

# 2. Test extraction manually (optional)
python -c "
from scripts.pipeline.processor import DocumentProcessor
proc = DocumentProcessor()
text = proc._extract_pdf_text('data/raw/research.pdf')
print(f'Extracted {len(text)} chars from PDF')
print(text[:500])  # Preview
"

# 3. Run pipeline
python scripts/pipeline/run.py

# 4. Verify chunks created
grep "research.pdf" data/processed/chunks.jsonl | head -1 | jq .
```

### Example Output with PDFs

```bash
python scripts/pipeline/run.py

# Output:
# 🚀 Starting pipeline...
# 📁 Scanning data/raw directory...
#    Found 30 files
# 🔍 Computing diff with previous run...
#    New:       5
#    Changed:   0
#    Unchanged: 25
# ⚙️  Processing 5 file(s)...
#    ✓ data/raw/orca_research.pdf (23 chunks)
#    ✓ data/raw/migration.txt (3 chunks)
#    ✗ data/raw/encrypted.pdf: PDF is password-protected
#    ✓ data/raw/diet.md (12 chunks)
#    ✓ data/raw/behavior.pdf (18 chunks)
# 🔨 Building FAISS index...
# ============================================================
# PIPELINE RUN SUMMARY
# ============================================================
# Duration:         52.3s
# Docs processed:   4
# Docs skipped:     25
# Chunks created:   56
# Failures:         1  (encrypted.pdf)
# ============================================================
```

---

## Questions to Consider Before Implementing

1. **File size limits**: Should we skip files >10MB? (Recommended: Yes, add check to prevent huge API costs)
2. **PDF page limits**: Max pages per PDF? (Recommended: 50 pages)
3. **Error handling**: Retry API calls or fail fast? (Add retry logic to embeddings if needed)
4. **Concurrency**: Process files in parallel? (Use `concurrent.futures` for batch processing)
5. **Chunk strategy**: Fixed-size or semantic splitting? (Current: fixed, could upgrade to LangChain splitters)
6. **OCR support**: Need to handle scanned PDFs? (Only if you have many scanned docs - adds complexity)

---

## Estimated Implementation Time

| Component | Time | Difficulty |
|-----------|------|------------|
| file_scanner.py | 30 min | Easy |
| manifest.py | 1 hour | Medium |
| metrics.py | 45 min | Easy |
| processor.py | 1.5 hours | Medium |
| run.py | 1 hour | Medium |
| Tests | 1 hour | Easy |
| Integration testing | 1 hour | Easy |
| **Total** | **6-7 hours** | - |

---

## Review Checklist for This Plan

Before implementing, confirm:
- [ ] Architecture makes sense for your use case
- [ ] Metrics tracked are sufficient (or add more)
- [ ] File formats are correct (.txt, .md - need .pdf?)
- [ ] Error handling strategy is acceptable
- [ ] Manifest structure includes all needed fields
- [ ] Performance targets are realistic for your data volume
- [ ] Testing strategy is sufficient

---

**Ready to implement? Review this doc, ask questions, then we'll build it together.**
