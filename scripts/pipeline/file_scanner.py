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