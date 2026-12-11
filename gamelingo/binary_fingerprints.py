"""Bounded binary-string fingerprints for identifying game engines.

This module performs read-only sampling of executable/library files. It does not
execute binaries, load plugins, or parse untrusted executable structures.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

BINARY_SUFFIXES = {".exe", ".dll", ".so", ".dylib"}
SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", "crashreports", "logs",
    "shadercache", "easyanticheat", "battleye", "redist", "support",
}

# Only engine/runtime identifiers are included. Middleware such as FMOD, Wwise,
# Bink, Steamworks and anti-cheat libraries is intentionally excluded.
SIGNATURES = {
    "Unity": ("unityplayer", "unityengine", "gameassembly", "il2cpp"),
    "Unreal Engine": ("unreal engine", "unrealengine", "fengineloop", "ue4game", "ue5game", "unrealeditor"),
    "Godot": ("godot engine", "godotsharp", "gdscript"),
    "CryEngine": ("cryengine", "crysystem", "crygame"),
    "Frostbite": ("frostbite engine", "frostbite"),
    "RE Engine": ("re engine", "reframework"),
    "GameMaker": ("gamemaker", "yoyo games"),
    "Ren'Py": ("ren'py", "renpy"),
    "Amazon Lumberyard": ("amazon lumberyard", "lumberyard"),
    "O3DE": ("o3de", "open 3d engine"),
    "REDengine": ("redengine",),
    "RAGE": ("rage engine", "rage::"),
    "Source 2": ("source 2", "source2"),
    "Source Engine": ("valve source", "source engine", "vengineserver"),
    "MonoGame": ("monogame framework", "monogame"),
    "XNA": ("microsoft.xna.framework",),
    "Panda3D": ("panda3d",),
    "OGRE": ("ogre engine", "ogremain"),
}

# Stronger, relatively distinctive markers earn more confidence than generic
# product-name strings. These are intentionally conservative heuristics.
DISTINCTIVE = {
    "Unity": {"unityplayer", "gameassembly", "il2cpp"},
    "Unreal Engine": {"fengineloop", "ue4game", "ue5game", "unrealeditor"},
    "Godot": {"godot engine", "godotsharp", "gdscript"},
    "CryEngine": {"crysystem", "crygame"},
    "Frostbite": {"frostbite engine"},
    "GameMaker": {"yoyo games"},
    "Ren'Py": {"ren'py"},
    "Amazon Lumberyard": {"amazon lumberyard"},
    "O3DE": {"open 3d engine"},
    "REDengine": {"redengine"},
    "Source 2": {"source 2"},
    "Source Engine": {"vengineserver", "valve source"},
}


def _sample_file(path: Path, remaining: int, head_limit: int, tail_limit: int) -> bytes:
    """Read bounded head/tail samples, tolerating locked or malformed files."""
    try:
        size = path.stat().st_size
        if size <= 0 or remaining <= 0:
            return b""
        with path.open("rb") as stream:
            head = stream.read(min(head_limit, remaining, size))
            remaining -= len(head)
            tail = b""
            if remaining > 0 and size > len(head):
                stream.seek(max(len(head), size - min(tail_limit, remaining)))
                tail = stream.read(min(tail_limit, remaining, size - len(head)))
        return head + tail
    except (OSError, PermissionError, ValueError):
        return b""


def _extract_strings(sample: bytes) -> set[str]:
    found = set()
    for raw in re.findall(rb"[\x20-\x7e]{5,}", sample):
        try:
            found.add(raw.decode("ascii").casefold())
        except UnicodeDecodeError:
            continue
    for raw in re.findall(rb"(?:[\x20-\x7e]\x00){5,}", sample):
        try:
            found.add(raw.decode("utf-16le").casefold())
        except UnicodeDecodeError:
            continue
    return found


def scan_binary_fingerprints(
    root: Path,
    *,
    max_files: int = 24,
    max_depth: int = 7,
    max_inventory_files: int = 30000,
    max_total_bytes: int = 16 * 1024 * 1024,
    head_bytes: int = 1024 * 1024,
    tail_bytes: int = 256 * 1024,
) -> list[dict]:
    """Return engine candidates from bounded ASCII/UTF-16LE binary strings.

    At most max_files binaries and max_total_bytes are sampled. Files are never
    executed or modified. This deliberately does not claim to unpack protected
    or compressed binaries.
    """
    root = Path(root)
    try:
        root = root.resolve()
    except OSError:
        return []
    if not root.is_dir() or max_files <= 0 or max_total_bytes <= 0:
        return []

    binaries = []
    inspected_files = 0
    for current, dirs, files in os.walk(root, followlinks=False):
        rel_dir = Path(current).relative_to(root)
        if len(rel_dir.parts) >= max_depth:
            dirs[:] = []
        dirs[:] = [
            name for name in dirs
            if name.casefold() not in SKIP_DIRS
            and not (Path(current) / name).is_symlink()
        ]
        for filename in files:
            inspected_files += 1
            if inspected_files > max_inventory_files:
                break
            path = Path(current) / filename
            if path.suffix.casefold() not in BINARY_SUFFIXES or path.is_symlink():
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size < 4:
                continue
            rel = path.relative_to(root).as_posix()
            priority = 0 if path.suffix.casefold() == ".exe" else 1
            binaries.append((priority, rel.casefold(), path, rel))
        if inspected_files > max_inventory_files:
            break
    binaries.sort(key=lambda item: (item[0], item[1]))

    budget = max_total_bytes
    candidates = {}
    for _, _, path, relative in binaries[:max_files]:
        if budget <= 0:
            break
        sample = _sample_file(path, budget, head_bytes, tail_bytes)
        if not sample:
            continue
        budget -= len(sample)
        strings = _extract_strings(sample)
        if not strings:
            continue
        joined = "\n".join(strings)
        for engine, markers in SIGNATURES.items():
            hits = sorted(marker for marker in markers if marker in joined)
            if not hits:
                continue
            distinctive = sorted(set(hits) & DISTINCTIVE.get(engine, set()))
            score = min(88, 68 + (10 if distinctive else 0) + min(10, max(0, len(hits) - 1) * 4))
            row = candidates.setdefault(engine, {
                "engine": engine,
                "confidence": 0,
                "evidence": [],
                "strong_signals": 0,
                "supporting_signals": 0,
                "binary_signals": 0,
            })
            row["confidence"] = max(row["confidence"], score)
            row["binary_signals"] += len(hits)
            row["evidence"].extend(
                f"{relative} [binary string: {marker}]" for marker in hits
            )

    results = []
    for row in candidates.values():
        row["evidence"] = sorted(set(row["evidence"]))[:8]
        results.append(row)
    results.sort(key=lambda item: (-item["binary_signals"], -item["confidence"], item["engine"]))
    return results
