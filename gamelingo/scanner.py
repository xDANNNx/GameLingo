"""Inspect a selected game directory and identify likely engine/file signatures."""
from pathlib import Path
import os
from gamelingo.engine_detection import detect_engine
from gamelingo.adapters import inspect_capabilities

TEXT_EXTS={".txt",".srt",".vtt",".ass",".ssa",".csv",".tsv",".json",".xml",".ini",".po",".yaml",".yml",".loc",".strings",".properties",".toml",".rpy",".tres",".tscn",".gd"}
ARCHIVE_EXTS={".pak",".utoc",".ucas",".bundle",".assets",".resource",".ress",".bank",".bnk",".wem",".pck",".rpa",".rpyc",".locres"}
SKIP_DIRS={".git","__pycache__","node_modules","binaries","crashreports","logs","shadercache","windows"}


def inspect_game(root:Path):
    root=Path(root)
    if not root.is_dir():
        raise ValueError("The selected game path is not a folder.")
    detection=detect_engine(root)
    engine=detection["engine"]
    text_count=archive_count=0
    for current,directories,files in os.walk(root,followlinks=False):
        directories[:]=[d for d in directories if d.lower() not in SKIP_DIRS and not (Path(current)/d).is_symlink()]
        for filename in files:
            suffix=Path(filename).suffix.lower()
            text_count += int(suffix in TEXT_EXTS)
            archive_count += int(suffix in ARCHIVE_EXTS)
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
