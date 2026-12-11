from pathlib import Path

TEXT_EXTS={".txt",".srt",".vtt",".ass",".ssa",".csv",".tsv",".json",".xml",".ini",".po",".yaml",".yml",".loc",".strings",".properties",".toml",".rpy"}
ARCHIVE_EXTS={".pak",".utoc",".ucas",".bundle",".assets",".resource",".ress",".bank",".bnk",".wem",".pck",".rpa"}
SKIP_DIRS={".git","__pycache__","node_modules","binaries","crashreports","logs","shadercache"}


def inspect_game(root:Path):
    root=Path(root)
    if not root.is_dir():
        raise ValueError("The selected game path is not a folder.")
    try:
        top={p.name.lower() for p in root.iterdir()}
        dirs={p.name.lower() for p in root.iterdir() if p.is_dir()}
    except OSError as exc:
        raise OSError(f"Cannot read game folder: {exc}") from exc

    if "globalgamemanagers" in top or "unityplayer.dll" in top or any(x.endswith("_data") for x in dirs):
        engine="Unity"
    elif ("engine" in dirs and "content" in dirs) or any(x.suffix.lower() in {".pak",".utoc",".ucas"} for x in root.iterdir() if x.is_file()):
        engine="Unreal Engine"
    elif "project.godot" in top or any(x.suffix.lower()==".pck" for x in root.iterdir() if x.is_file()):
        engine="Godot"
    elif any(x.suffix.lower() in {".rpa",".rpy"} for x in root.iterdir() if x.is_file()):
        engine="Ren'Py"
    else:
        engine="Unknown"

    text_count=archive_count=0
    for current, directories, files in __import__("os").walk(root):
        directories[:] = [d for d in directories if d.lower() not in SKIP_DIRS]
        for filename in files:
            suffix=Path(filename).suffix.lower()
            text_count += suffix in TEXT_EXTS
            archive_count += suffix in ARCHIVE_EXTS
    return {"name":root.name,"path":str(root),"engine":engine,"text_files":text_count,"archives":archive_count}
