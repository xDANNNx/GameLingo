"""Evidence-based game engine identification.

Detection is heuristic and intentionally reports confidence/evidence instead of
pretending every proprietary or heavily modified engine is identifiable.
The registry covers commercial, indie, open-source, legacy and web runtimes.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from gamelingo.binary_fingerprints import scan_binary_fingerprints

SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", "windows", "windowsnoeditor",
    "crashreports", "logs", "shadercache", "easyanticheat", "battleye",
    "redist", "redistributables", "_commonredist", "support",
}

# Each rule has one or more strong signatures and optional corroborating clues.
# Signals are relative paths or file/directory name patterns, not file contents.
RULES = [
    ("Unity", 95, (r"(^|/)unityplayer\.dll$", r"(^|/)globalgamemanagers$", r"(^|/)globalgamemanagers\.assets$"),
     (r"(^|/)[^/]+_data/managed/assembly-csharp\.dll$", r"(^|/)gameassembly\.dll$", r"(^|/)resources\.assets$")),
    ("Unreal Engine", 95, (r"\.uproject$", r"(^|/)engine/binaries/", r"(^|/)content/paks/.*\.(pak|utoc|ucas)$"),
     (r"-win64-shipping\.exe$", r"\.uasset$", r"\.locres$")),
    ("Godot", 95, (r"(^|/)project\.godot$",),
     (r"\.pck$", r"\.tscn$", r"\.gd$", r"\.gdc$")),
    ("Ren'Py", 95, (r"(^|/)renpy/__init__\.py$", r"\.rpa$"),
     (r"\.rpyc$", r"(^|/)game/.*\.rpy$")),
    ("GameMaker", 90, (r"(^|/)data\.win$", r"(^|/)data\.ios$"),
     (r"(^|/)options\.ini$", r"(^|/)snd_[^/]+\.ogg$", r"(^|/)audiogroup\d+\.dat$")),
    ("RPG Maker MV/MZ", 92, (r"(^|/)js/rpg_core\.js$", r"(^|/)www/js/rpg_core\.js$", r"(^|/)www/data/system\.json$"),
     (r"(^|/)data/actors\.json$", r"(^|/)www/data/actors\.json$", r"(^|/)package\.json$")),
    ("RPG Maker VX/Ace/XP", 92, (r"(^|/)game\.rgss(ad|2a|3a)$", r"(^|/)rgss\d+\.dll$"),
     (r"(^|/)game\.ini$", r"(^|/)data/scripts\.rvdata2?$")),
    ("RPG Maker 2000/2003", 92, (r"(^|/)rpg_rt\.exe$", r"(^|/)rpg_rt\.ldb$"),
     (r"(^|/)rpg_rt\.lmt$", r"(^|/)rpg_rt\.ini$")),
    ("RPG Developer Bakin", 85, (r"(^|/)bakinproject\.json$", r"(^|/)game\.project\.json$"),
     (r"\.bakin$", r"(^|/)projectsettings\.json$")),
    ("WOLF RPG Editor", 90, (r"(^|/)data\.wolf$",),
     (r"(^|/)wolf\.exe$", r"(^|/)game\.dat$")),
    ("Unreal Engine 3", 88, (r"\.upk$", r"\.udk$"),
     (r"(^|/)cookedpc/", r"(^|/)engine\.dll$")),
    ("CryEngine", 90, (r"(^|/)cryengine\.dll$", r"(^|/)gamesdk\.dll$"),
     (r"(^|/)game\.sdk$", r"(^|/)engine\.pak$", r"(^|/)game/crytek/")),
    ("Amazon Lumberyard", 88, (r"(^|/)lmbr_waf\.bat$", r"(^|/)lumberyard\.exe$"),
     (r"(^|/)game/.*\.pak$", r"(^|/)engine\.json$")),
    ("O3DE", 88, (r"(^|/)o3de\.manifest\.json$", r"(^|/)project\.json$"),
     (r"(^|/)gem\.json$", r"(^|/)azcore\.dll$")),
    ("Frostbite", 82, (r"(^|/)cas_\d+\.cas$", r"(^|/)initfs_win(32|64)$"),
     (r"(^|/)data/win32/", r"(^|/)data/win64/", r"(^|/)patch/")),
    ("RE Engine", 85, (r"(^|/)re_chunk_000\.pak$",),
     (r"(^|/)re_chunk_000\.pck$", r"(^|/)dinput8\.dll$")),
    ("RAGE", 88, (r"(^|/)x64[a-z]\.rpf$", r"(^|/)update/update\.rpf$"),
     (r"(^|/)common\.rpf$", r"(^|/)gta5\.exe$", r"(^|/)playgtav\.exe$")),
    ("REDengine", 88, (r"(^|/)redengine\.dll$", r"(^|/)content/content0\.archive$"),
     (r"\.archive$", r"(^|/)witcher3\.exe$")),
    ("Creation Engine", 88, (r"(^|/)starfield\.exe$", r"(^|/)fallout4\.exe$", r"(^|/)skyrimse\.exe$"),
     (r"\.ba2$", r"\.bsa$", r"(^|/)data/strings/.*\.strings$")),
    ("Gamebryo", 84, (r"(^|/)oblivion\.exe$", r"(^|/)morrowind\.exe$", r"(^|/)fallout3\.exe$"),
     (r"\.bsa$", r"(^|/)gamebryo\.dll$")),
    ("Clausewitz", 86, (r"(^|/)pdx_settings\.txt$", r"(^|/)launcher-settings\.json$"),
     (r"(^|/)common/defines/", r"(^|/)common/scripted_effects/", r"\.cwt$")),
    ("Source 2", 88, (r"(^|/)gameinfo.gi$", r"(^|/)source2\.dll$"),
     (r"\.vpk$", r"(^|/)steamapps/common/dota 2 beta/")),
    ("Source Engine", 88, (r"(^|/)gameinfo\.txt$", r"(^|/)hl2\.exe$"),
     (r"\.vpk$", r"(^|/)engine\.dll$", r"(^|/)steam_appid\.txt$")),
    ("GoldSrc", 88, (r"(^|/)hl\.exe$", r"(^|/)hw\.dll$"),
     (r"(^|/)valve/cl_dlls/", r"\.wad$", r"(^|/)liblist\.gamedll$")),
    ("id Tech 1 / Doom", 88, (r"(^|/)(doom|doom2|freedoom|heretic|hexen)\.wad$", r"(^|/)(gzdoom|zandronum|doom)\.exe$"),
     (r"\.wad$", r"(^|/)zscript\.txt$")),
    ("id Tech 2 / Quake", 85, (r"(^|/)id1/pak\d+\.pak$", r"(^|/)quake\.exe$"),
     (r"\.pak$", r"(^|/)progs\.dat$")),
    ("id Tech 3", 86, (r"(^|/)baseq3/pak\d+\.pk3$", r"(^|/)quake3\.exe$"),
     (r"\.pk3$", r"(^|/)q3config\.cfg$")),
    ("Build Engine", 84, (r"(^|/)sw\.grp$", r"(^|/)blood\.grp$"),
     (r"(^|/)duke3d\.grp$", r"(^|/)build\.exe$")),
    ("Adventure Game Studio", 92, (r"(^|/)acsetup\.cfg$", r"(^|/)ac2game\.dat$"),
     (r"(^|/)winsetup\.exe$", r"(^|/)agsgame\.exe$")),
    ("KiriKiri", 92, (r"(^|/)data\.xp3$", r"(^|/)krkr\.exe$"),
     (r"\.xp3$", r"(^|/)plugin/")),
    ("SCUMM", 88, (r"(^|/)monkey\.000$", r"(^|/)scummvm\.ini$"),
     (r"\.la[0-9]$", r"\.lfl$", r"(^|/)resource\.000$")),
    ("Sierra SCI", 88, (r"(^|/)resource\.map$",),
     (r"(^|/)resource\.\d+$", r"(^|/)sierra\.exe$")),
    ("Clickteam Fusion", 86, (r"(^|/)mmf2\.dll$", r"(^|/)fusion\.dll$"),
     (r"(^|/)data\.bin$", r"(^|/)fusion\.dll$")),
    ("Construct 2/3", 90, (r"(^|/)c2runtime\.js$", r"(^|/)c3runtime\.js$"),
     (r"(^|/)data\.js$", r"(^|/)scripts/instruct\.js$")),
    ("Defold", 90, (r"(^|/)game\.project$", r"(^|/)dmengine\.dll$"),
     (r"\.arcd$", r"(^|/)builtins\.zip$")),
    ("Cocos2d-x", 86, (r"(^|/)libcocos2d\.dll$", r"(^|/)cocos2d\.ini$"),
     (r"(^|/)project\.json$", r"(^|/)src/app\.js$")),
    ("LÖVE (Love2D)", 88, (r"\.love$",),
     (r"(^|/)love\.exe$", r"(^|/)conf\.lua$", r"(^|/)main\.lua$")),
    ("MonoGame", 86, (r"(^|/)monogame\.framework\.dll$",),
     (r"(^|/)content\.mgcb$", r"(^|/)fna\.dll$")),
    ("XNA", 86, (r"(^|/)microsoft\.xna\.framework\.dll$",),
     (r"(^|/)xnaframework\.content\.pipeline\.dll$",)),
    ("FNA", 88, (r"(^|/)fna\.dll$",),
     (r"(^|/)fna\.platform\.dll$", r"(^|/)content\.mgcb$")),
    ("Panda3D", 86, (r"(^|/)libpanda\.dll$", r"(^|/)panda3d\.core\.pyd$"),
     (r"\.p3d$", r"(^|/)p3d\.exe$")),
    ("OGRE", 84, (r"(^|/)ogremain\.dll$", r"(^|/)ogremain\.so$"),
     (r"(^|/)plugins\.cfg$",)),
    ("Irrlicht", 84, (r"(^|/)irrlicht\.dll$",),
     (r"(^|/)irrlicht\.cfg$",)),
    ("Adobe AIR", 86, (r"\.air$", r"(^|/)adobe air/"),
     (r"(^|/)meta-inf/air/",)),
    ("Phaser", 80, (r"(^|/)phaser\.js$", r"(^|/)phaser\.min\.js$"),
     (r"(^|/)index\.html$", r"(^|/)assets/")),
    ("PixiJS", 80, (r"(^|/)pixi\.js$", r"(^|/)pixi\.min\.js$"),
     (r"(^|/)index\.html$",)),
    ("OpenFL / HaxeFlixel", 84, (r"(^|/)lime\.ndll$", r"(^|/)openfl\.dll$"),
     (r"(^|/)nme\.ndll$", r"(^|/)project\.xml$")),
    ("Heaps", 84, (r"(^|/)hlboot\.dat$", r"(^|/)hl\.dll$"),
     (r"(^|/)res/boot\.js$",)),
    ("libGDX", 84, (r"(^|/)gdx\.jar$",),
     (r"(^|/)assets/.*\.atlas$", r"(^|/)lwjgl\.dll$")),
    ("Java / LWJGL", 78, (r"(^|/)jre/bin/server/jvm\.dll$",),
     (r"\.jar$", r"(^|/)lwjgl\.dll$")),
    ("PICO-8", 90, (r"\.p8$", r"\.p8\.png$"),
     (r"(^|/)pico8\.exe$",)),
    ("TIC-80", 90, (r"\.tic$",),
     (r"(^|/)tic80\.exe$",)),
    ("GDevelop", 88, (r"(^|/)gdjs-evt-tools\.js$", r"(^|/)runtimegame\.min\.js$"),
     (r"(^|/)game\.json$", r"(^|/)gd\.js$")),
    ("TyranoBuilder", 88, (r"(^|/)tyrano\.js$",),
     (r"(^|/)tyrano/plugins/", r"(^|/)data/scenario/.*\.ks$")),
    ("ChoiceScript", 86, (r"(^|/)choicescript\.js$",),
     (r"(^|/)scenes/startup\.txt$", r"(^|/)web/choicescript/")),
    ("GameGuru", 86, (r"(^|/)gamecore\.dll$",),
     (r"(^|/)gameguru\.exe$", r"(^|/)files/gamecore/")),
    ("Gideros", 86, (r"(^|/)gideros\.dll$",),
     (r"(^|/)main\.lua$", r"(^|/)luafiles/")),
    ("Blitz3D", 88, (r"(^|/)blitz3d\.dll$", r"(^|/)blitz3d\.exe$"),
     (r"(^|/)blitzcc\.exe$",)),
    ("3D GameStudio", 86, (r"(^|/)acknex\.exe$",),
     (r"(^|/)acknex\.dll$", r"(^|/)wed\.exe$")),
    ("KEX Engine", 88, (r"(^|/)kexengine\.dll$",),
     (r"(^|/)kexengine\.exe$", r"(^|/)kexengine/")),
    ("Electron wrapper", 80, (r"(^|/)resources/app\.asar$",),
     (r"(^|/)electron\.exe$",)),
    ("NW.js wrapper", 80, (r"(^|/)nw\.dll$",),
     (r"(^|/)package\.json$",)),
]

# Compile once; rules remain human-editable and can be extended without code changes.
_COMPILED = [
    (name, base, tuple(re.compile(p, re.I) for p in strong),
     tuple(re.compile(p, re.I) for p in supporting))
    for name, base, strong, supporting in RULES
]


def _collect_paths(root: Path, max_files: int = 30000, max_depth: int = 7):
    paths = []
    try:
        root = Path(root).resolve()
    except OSError:
        return paths
    if not root.is_dir():
        return paths
    for current, dirs, files in os.walk(root, followlinks=False):
        rel_dir = Path(current).relative_to(root)
        depth = len(rel_dir.parts)
        dirs[:] = [
            d for d in dirs
            if d.lower() not in SKIP_DIRS and not (Path(current) / d).is_symlink()
        ]
        if depth >= max_depth:
            dirs[:] = []
        for name in files:
            try:
                rel = (rel_dir / name).as_posix().lower()
                paths.append(rel)
                if len(paths) >= max_files:
                    return paths
            except (OSError, ValueError):
                continue
    return paths


def detect_engine(root: Path, exe: Path | None = None, paths=None):
    """Return primary and secondary candidates with confidence and evidence."""
    root = Path(root)
    if paths is None:
        paths = _collect_paths(root)
    normalized = [str(p).replace("\\", "/").lower().lstrip("./") for p in paths]
    if exe:
        try:
            exe_rel = Path(exe).resolve().relative_to(root.resolve()).as_posix().lower()
            normalized.append(exe_rel)
        except (OSError, ValueError):
            normalized.append(Path(exe).name.lower())
    candidates = []
    for name, base, strong, supporting in _COMPILED:
        strong_hits = sorted({p for p in normalized if any(rx.search(p) for rx in strong)})
        support_hits = sorted({p for p in normalized if any(rx.search(p) for rx in supporting)})
        if not strong_hits and len(support_hits) < 2:
            continue
        score = min(99, base + min(7, max(0, len(strong_hits)-1)*2) + min(5, len(support_hits)))
        if not strong_hits:
            score = min(score, 68)
        evidence = (strong_hits[:4] + support_hits[:4])[:8]
        candidates.append({
            "engine": name, "confidence": score, "evidence": evidence,
            "strong_signals": len(strong_hits), "supporting_signals": len(support_hits),
        })
    # Add read-only binary-string evidence using strict sampling limits.
    for binary in scan_binary_fingerprints(root):
        existing = next((item for item in candidates if item["engine"] == binary["engine"]), None)
        if existing:
            existing["confidence"] = max(existing["confidence"], binary["confidence"])
            existing["evidence"] = sorted(set(existing["evidence"] + binary["evidence"]))[:8]
            existing["binary_signals"] = binary["binary_signals"]
        else:
            candidates.append(binary)

    # Prefer stronger signature counts; confidence breaks ties. A web wrapper is
    # metadata, not necessarily the game's actual engine, so rank it last.
    candidates.sort(key=lambda c: (
        c["engine"] in {"Electron wrapper", "NW.js wrapper"},
        -(c.get("strong_signals", 0) + c.get("binary_signals", 0)), -c["confidence"], c["engine"]
    ))
    if not candidates:
        return {
            "engine": "Unknown / proprietary",
            "confidence": 0,
            "evidence": [],
            "candidates": [],
            "note": "No reliable known-engine fingerprint was found. The game may use a proprietary, modified, packed, or not-yet-catalogued engine.",
        }
    primary = candidates[0]
    return {
        "engine": primary["engine"],
        "confidence": primary["confidence"],
        "evidence": primary["evidence"],
        "candidates": candidates[:5],
        "note": "Heuristic path and sampled binary-string match; verify the evidence before selecting engine-specific tools. Protected, packed, or custom binaries may remain unidentified.",
    }
