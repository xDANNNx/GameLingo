"""Engine capability profiles. Detection is not a promise to unpack proprietary data."""
from pathlib import Path

PROFILES={
    "Unity":{
        "readable":{".json",".xml",".csv",".tsv",".txt",".po",".srt",".vtt",".ass",".ini",".yaml",".yml"},
        "packed":[".assets",".bundle",".resource",".ress"],
        "notes":"Unity text catalogs are supported. Serialized assets and AssetBundles need a version-matched Unity asset reader; no blind rewriting.",
    },
    "Unreal Engine":{
        "readable":{".json",".xml",".csv",".tsv",".txt",".po",".srt",".vtt",".ini"},
        "packed":[".pak",".utoc",".ucas",".locres"],
        "notes":"Loose localization files can be processed. PAK/IoStore and LOCRES require compatible Unreal tooling and version checks.",
    },
    "Godot":{
        "readable":{".json",".csv",".tsv",".po",".translation",".tres",".tscn",".gd",".txt"},
        "packed":[".pck"],
        "notes":"Loose project resources are candidates. PCK extraction is not enabled unless a compatible reader is added.",
    },
    "Ren'Py":{
        "readable":{".rpy",".po",".rpyc"},
        "packed":[".rpa",".rpyc"],
        "notes":"Source RPY/PO files are readable. Compiled scripts and RPA archives need version-compatible tooling.",
    },
    "Unknown":{
        "readable":{".json",".xml",".csv",".tsv",".txt",".po",".srt",".vtt",".ass",".ini",".properties",".yaml",".yml",".toml",".strings"},
        "packed":[],
        "notes":"Generic text extraction only. Select a game-specific adapter after identifying its formats.",
    },
}


def profile_for(engine):
    return PROFILES.get(engine,PROFILES["Unknown"])


def inspect_capabilities(root, engine):
    root=Path(root)
    profile=profile_for(engine)
    seen=set()
    try:
        for p in root.rglob("*"):
            if p.is_file():
                suffix=p.suffix.lower()
                if suffix in profile["readable"] or suffix in profile["packed"]:
                    seen.add(suffix)
    except (OSError,PermissionError):
        pass
    return {
        "readable_formats":sorted(seen & profile["readable"]),
        "packed_formats":sorted(seen & set(profile["packed"])),
        "notes":profile["notes"],
    }
