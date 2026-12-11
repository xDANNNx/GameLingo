"""Inspect a selected game directory and identify likely engine/file signatures."""
from pathlib import Path
from gamelingo.engine_detection import detect_engine, _collect_paths
from gamelingo.adapters import inspect_capabilities

TEXT_EXTS={".txt",".srt",".vtt",".ass",".ssa",".csv",".tsv",".json",".xml",".ini",".po",".yaml",".yml",".loc",".strings",".properties",".toml",".rpy",".tres",".tscn",".gd"}
ARCHIVE_EXTS={".pak",".utoc",".ucas",".bundle",".assets",".resource",".ress",".bank",".bnk",".wem",".pck",".rpa",".rpyc",".locres"}
SKIP_DIRS={".git","__pycache__","node_modules","binaries","crashreports","logs","shadercache","windows"}


def inspect_game(root:Path):
    root=Path(root)
    if not root.is_dir():
        raise ValueError("The selected game path is not a folder.")
    # Reuse the same bounded inventory for classification and capability counts.
    # This avoids a second unbounded full-tree traversal on large game drives.
    paths=_collect_paths(root)
    detection=detect_engine(root,paths=paths)
    engine=detection["engine"]
    text_count=sum(Path(path).suffix.lower() in TEXT_EXTS for path in paths)
    archive_count=sum(Path(path).suffix.lower() in ARCHIVE_EXTS for path in paths)
    capabilities=inspect_capabilities(root,engine)
    return {
        "name":root.name,"path":str(root),"engine":engine,
        "engine_confidence":detection["confidence"],
        "engine_evidence":detection["evidence"],
        "engine_candidates":detection["candidates"],
        "engine_detection_note":detection["note"],
        "text_files":text_count,"archives":archive_count,
        "readable_formats":capabilities["readable_formats"],
        "packed_formats":capabilities["packed_formats"],
        "adapter_notes":capabilities["notes"],
    }
