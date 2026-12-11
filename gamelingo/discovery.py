"""Discover manually installed Windows games without requiring a store launcher.

The scanner is deliberately bounded: it checks common install roots, uninstall
registry entries, and user-selected folders/drives. It never changes game files.
"""
from __future__ import annotations
import os
import re
import sys
from pathlib import Path

SKIP_DIRS={
    "$recycle.bin","system volume information","windows","programdata",
    "appdata","$windows.~bt","$windows.~ws",".git","node_modules",
    "__pycache__","crashreports","logs","redist","redistributables",
    "easyanticheat","battleye","support","_commonredist"
}
NON_GAME_EXE=re.compile(
    r"(unins\d*|uninstall|setup|installer|launcher_update|crashreport|"
    r"redist|vc_redist|dxsetup|prereq|benchmark|server|dedicatedserver)",
    re.I
)
GAME_MARKERS={
    "Unity":("UnityPlayer.dll","globalgamemanagers"),
    "Unreal Engine":("Engine/Binaries","Engine/Content","Content/Paks"),
    "Godot":("project.godot",),
    "Ren'Py":("renpy","game/script.rpy"),
}


def _registry_roots():
    if sys.platform != "win32":
        return []
    roots=[]
    try:
        import winreg
        locations=[
            (winreg.HKEY_LOCAL_MACHINE,r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE,r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER,r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        for hive,key_path in locations:
            try:
                key=winreg.OpenKey(hive,key_path)
            except OSError:
                continue
            with key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    try:
                        sub=winreg.OpenKey(key,winreg.EnumKey(key,i))
                        with sub:
                            name=winreg.QueryValueEx(sub,"DisplayName")[0]
                            install=winreg.QueryValueEx(sub,"InstallLocation")[0]
                        if name and install and Path(install).is_dir():
                            roots.append((Path(install),str(name)))
                    except OSError:
                        continue
    except (ImportError,OSError):
        pass
    return roots


def _common_roots():
    roots=[]
    if sys.platform=="win32":
        for var in ("ProgramFiles","ProgramFiles(x86)","ProgramW6432","LOCALAPPDATA","APPDATA","PUBLIC"):
            value=os.environ.get(var)
            if value:
                base=Path(value)
                for child in ("Games","Game","XboxGames","GOG Games","Epic Games","Ubisoft","EA Games","Battle.net","itch"):
                    roots.append(base/child)
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            drive=Path(f"{letter}:/")
            if drive.exists():
                for child in ("Games","Games2","My Games","Installed Games","XboxGames","SteamLibrary","GOG Games"):
                    roots.append(drive/child)
    return roots


def _engine_for(folder:Path, exe:Path|None=None):
    try:
        names={p.name.lower() for p in folder.iterdir()}
        dirs={p.name.lower() for p in folder.iterdir() if p.is_dir()}
    except OSError:
        names=set(); dirs=set()
    if "unityplayer.dll" in names or "globalgamemanagers" in names or any(n.endswith("_data") for n in dirs):
        return "Unity"
    if "engine" in dirs and ("content" in dirs or "binaries" in dirs):
        return "Unreal Engine"
    if "engine" in dirs and any(p.is_dir() and ((p/"Content").is_dir() or (p/"Binaries").is_dir()) for p in folder.iterdir()):
        return "Unreal Engine"
    if any(p.suffix.lower()==".uproject" for p in folder.iterdir() if p.is_file()):
        return "Unreal Engine"
    if "project.godot" in names or any(n.endswith(".pck") for n in names):
        return "Godot"
    if any(n.endswith(".rpa") for n in names) or "renpy" in dirs:
        return "Ren'Py"
    if exe:
        try:
            if any((exe.parent/p).exists() for p in ("data","Data","Content","content","StreamingAssets")):
                return "Custom / Unknown"
        except OSError:
            pass
    return "Unknown"


def _candidate_exes(folder:Path):
    try:
        files=list(folder.iterdir())
    except OSError:
        return []
    found=[]
    for p in files:
        try:
            if not p.is_file() or p.suffix.lower()!=".exe" or NON_GAME_EXE.search(p.stem):
                continue
            if p.stat().st_size<150_000:
                continue
            found.append(p)
        except OSError:
            continue
    return found


def _make_game(folder:Path, name=None, exe=None, source="folder scan"):
    folder=folder.resolve()
    engine=_engine_for(folder,exe)
    return {
        "name":name or folder.name,
        "path":str(folder),
        "engine":engine,
        "executable":str(exe.resolve()) if exe else "",
        "discovery_source":source,
    }


def discover_games(search_roots=None, max_directories=12000, max_depth=6):
    """Return probable game installs; scan is capped and does not open archives."""
    roots=[Path(p) for p in (search_roots or [])]
    registry=_registry_roots()
    candidates=[]
    for p,name in registry:
        candidates.append(_make_game(p,name,_candidate_exes(p)[0] if _candidate_exes(p) else None,"Windows uninstall registry"))
    roots.extend(_common_roots())
    roots.extend(Path(p) for p,_ in registry)
    unique={}
    visited=0
    for root in roots:
        try:
            root=root.resolve()
            if not root.is_dir():
                continue
        except (OSError,RuntimeError):
            continue
        # A selected folder that itself looks like a game should be offered.
        exes=_candidate_exes(root)
        if exes and (_engine_for(root,exes[0])!="Unknown" or len(exes)==1):
            item=_make_game(root,None,exes[0],"selected/common install root")
            unique[item["path"].casefold()]=item
        stack=[(root,0)]
        while stack and visited<max_directories:
            current,depth=stack.pop()
            visited+=1
            try:
                with os.scandir(current) as it:
                    entries=list(it)
            except (OSError,PermissionError):
                continue
            exe_paths=[]
            child_dirs=[]
            for entry in entries:
                try:
                    if entry.is_file(follow_symlinks=False) and entry.name.lower().endswith(".exe") and not NON_GAME_EXE.search(entry.name):
                        p=Path(entry.path)
                        if entry.stat(follow_symlinks=False).st_size>=150_000:
                            exe_paths.append(p)
                    elif entry.is_dir(follow_symlinks=False) and entry.name.lower() not in SKIP_DIRS:
                        child_dirs.append(Path(entry.path))
                except OSError:
                    continue
            if exe_paths:
                likely=[e for e in exe_paths if _engine_for(current,e)!="Unknown"]
                if likely or len(exe_paths)==1:
                    exe=sorted(likely or exe_paths,key=lambda p:p.stat().st_size,reverse=True)[0]
                    item=_make_game(current,None,exe,"manual install scan")
                    unique[item["path"].casefold()]=item
            if depth<max_depth:
                stack.extend((d,depth+1) for d in child_dirs)
    return sorted(unique.values(),key=lambda x:x["name"].casefold())
