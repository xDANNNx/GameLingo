"""Optional Unity asset reader for extracting TextAsset dialogue safely.

This adapter is read-only: it extracts text into the GameLingo catalog and never
rewrites Unity bundles or serialized files.
"""
from __future__ import annotations
import os
import re
from pathlib import Path

CANDIDATE_EXTENSIONS = {".assets", ".bundle", ".resource", ".ress"}
SKIP_DIRS = {".git", "__pycache__", "node_modules", "binaries", "crashreports", "logs", "shadercache", ".gamelingo-backups"}
MAX_FILES = 2500
MAX_FILE_SIZE = 1_500_000_000
MAX_RECORDS = 20_000
MAX_TEXT_LENGTH = 5000

def _is_readable_text(value: object) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not 2 <= len(text) <= MAX_TEXT_LENGTH or not re.search(r"[A-Za-z]", text):
        return False
    printable = sum(ch.isprintable() or ch in "\\r\\n\\t" for ch in text)
    return printable / max(1, len(text)) >= 0.92

def extract_unity_text_assets(game_root: str | Path) -> list[dict]:
    """Extract Unity TextAsset.m_Script strings without modifying game files."""
    root = Path(game_root).resolve()
    if not root.is_dir():
        raise ValueError("The selected Unity game folder does not exist.")
    try:
        import UnityPy
    except ImportError as exc:
        raise RuntimeError(
            "Unity asset extraction is unavailable. Reinstall GameLingo or run "
            "'python -m pip install UnityPy==1.25.0'."
        ) from exc

    records = []
    seen = set()
    visited = 0
    for current, directories, files in os.walk(root, followlinks=False):
        directories[:] = [
            name for name in directories
            if name.lower() not in SKIP_DIRS and not (Path(current) / name).is_symlink()
        ]
        for filename in files:
            path = Path(current) / filename
            if path.is_symlink() or path.suffix.lower() not in CANDIDATE_EXTENSIONS:
                continue
            try:
                size = path.stat().st_size
                if size <= 0 or size > MAX_FILE_SIZE:
                    continue
            except OSError:
                continue
            visited += 1
            if visited > MAX_FILES:
                return records
            try:
                environment = UnityPy.load(str(path))
                for obj in environment.objects:
                    try:
                        if obj.type.name != "TextAsset":
                            continue
                        asset = obj.parse_as_object()
                        text = getattr(asset, "m_Script", "")
                        if not _is_readable_text(text):
                            continue
                        name = str(getattr(asset, "m_Name", "") or "TextAsset")
                        path_id = getattr(obj, "path_id", "unknown")
                        relative = str(path.relative_to(root))
                        key = f"TextAsset:{path_id}:{name}"
                        normalized = text.strip()
                        identity = (relative, key, normalized)
                        if identity in seen:
                            continue
                        seen.add(identity)
                        records.append({
                            "file": relative, "key": key, "text": normalized,
                            "source_format": "unity_textasset",
                        })
                        if len(records) >= MAX_RECORDS:
                            return records
                    except Exception:
                        continue
            except Exception:
                continue
    return records
