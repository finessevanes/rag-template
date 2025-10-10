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