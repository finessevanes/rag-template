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