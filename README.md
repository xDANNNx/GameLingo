[![Download GameLingo for Windows](https://img.shields.io/badge/Download-Windows%20Installer-7657f6?logo=windows)](https://github.com/xDANNNx/GameLingo/releases/latest/download/GameLingo-Setup.exe)\n\n# GameLingo

**An independent game-localization assistant for Windows 10 and Windows 11.**

GameLingo discovers likely game installations, including manually copied games outside Steam or other launchers; inspects engine and file signatures; extracts readable strings; translates them with game-aware AI; and provides reversible patching for loose JSON and plain-text SRT/VTT subtitle files.

## Implemented

- PySide6 desktop application.
- Manual game discovery from a user-selected drive/folder, common game directories, and Windows uninstall registry entries.
- Candidate executable detection without requiring Steam, Epic, GOG, or another launcher.
- Evidence-based engine/runtime fingerprint detection across 60+ commercial, indie, legacy, open-source, and web-game technologies. Results combine relative-path fingerprints with bounded, read-only ASCII/UTF-16LE string sampling from EXE/DLL/SO/DYLIB files. Results include confidence, matched file evidence, and alternate candidates; unknown/proprietary builds are left unclassified rather than guessed. Binary sampling is capped by depth, file count, and total bytes; binaries are never executed or modified.
- Engine-aware readable/packed format inventory.
- UnityPy integration to extract readable Unity `TextAsset.m_Script` strings from `.assets`, `.bundle`, `.resource`, and `.ress` containers into the translation catalog.
- Optional Unreal Engine workflow through the separately installed UEExtractor CLI: extract PAK/IoStore localization into CSV, translate entries in GameLingo, and generate `.locres` output files.
- Optional Godot PCK extraction through separately installed Godot RE Tools (GDRE): extract `.pck` contents into a separate folder and index supported readable scripts/resources for translation.
- Text extraction from JSON, XML, SRT, VTT, ASS/SSA, PO, Ren'Py RPY, INI, properties, TOML, CSV/TSV, and plain text.
- Gemini contextual batch translation with response validation and retry handling.
- Bidirectional English ↔ Arabic translation controls for both file catalogs and live OCR overlay.
- Protected-token validation for game placeholders, printf variables, bracket tags, HTML markup, and escaped control sequences; a translation that alters these tokens is rejected instead of being silently written.
- Unicode-aware extraction so Arabic-only source strings can be translated into English as well.
- Reversible direct patching for loose JSON entries and plain-text SRT/VTT subtitle cues when extracted source text still matches exactly. Cue timing is retained; inline-markup cues are skipped. Timestamped backups and a manifest are created.
- Live OCR subtitle overlay using RapidOCR and MSS.
- JSON and CSV translation-catalog export.

## Engine identification scope

The detector currently includes fingerprints for Unity, Unreal Engine 3/4/5, Godot, Ren'Py, GameMaker, RPG Maker families (2000/2003, XP/VX/Ace, MV/MZ), RPG Developer Bakin, WOLF RPG Editor, CryEngine, Amazon Lumberyard, O3DE, Frostbite, RE Engine, RAGE, REDengine, Creation Engine, Gamebryo, Clausewitz, Source/Source 2, GoldSrc, id Tech/Doom/Quake, Build Engine, Adventure Game Studio, KiriKiri, SCUMM, Sierra SCI, Clickteam Fusion, Construct, Defold, Cocos2d-x, LÖVE, MonoGame, XNA, FNA, Panda3D, OGRE, Irrlicht, Adobe AIR, Phaser, PixiJS, OpenFL/HaxeFlixel, Heaps, libGDX, Java/LWJGL, PICO-8, TIC-80, GDevelop, TyranoBuilder, ChoiceScript, GameGuru, Gideros, Blitz3D, 3D GameStudio, KEX Engine, Electron and NW.js wrappers, plus other fingerprints in the registry.

Detection scans relative file paths and names with bounded depth/file counts, then samples a capped set of executable/library files for ASCII and UTF-16LE engine strings. A strong signature can identify an engine; weaker clues need corroboration. The UI displays the confidence score and exact matching paths. Multiple candidates may appear when a game bundles a separate launcher, middleware, or another game's tools. Electron/NW.js identify a wrapper only; the underlying game engine may still be unknown. No heuristic detector can guarantee recognition of every proprietary, renamed, packed, forked, obfuscated, or custom engine. Binary string sampling is not full disassembly, PE import analysis, or archive unpacking; it can miss signatures outside sampled regions or in compressed/encrypted binaries. SteamDB's public methodology likewise describes filename-pattern detection as heuristic and documents unavoidable false positives/negatives. See [SteamDB technology detection](https://steamdb.info/tech/) and [its detection-rule methodology](https://github.com/SteamDatabase/FileDetectionRuleSets).

A detected engine is a technology classification, **not** a promise that GameLingo can extract or patch its archives. Adapter support is tracked separately below.

## Direct game modification: supported scope

Direct in-place translation currently supports **loose JSON files and plain-text SRT/VTT subtitles**. Other extracted formats remain catalog/overlay-only until dedicated safe writers are added. GameLingo backs up each original file before writing and records a restoration manifest. If the original text no longer matches, the entry is skipped; unsupported formats are never rewritten.

Unity `TextAsset` extraction is available through **Extract Unity assets**. It is read-only and catalog-only; translations are not written back into Unity bundles. For Unreal, the optional UEExtractor adapter can read supported PAK/IoStore localization and build standalone `.locres` files from translated CSV. It does **not** rewrite or repack PAK/IoStore archives, and GameLingo does not automatically install the generated `.locres` into a game. The correct culture folder and LOCRES version must be verified per title. Some games require an AES key or `.usmap` mapping file; encrypted or custom archive layouts may remain inaccessible. Godot PCK extraction is available through GDRE, but PCK repacking and automatic translation patching are not yet enabled. Embedded Godot executable extraction, encrypted PCK key entry, and compiled GDScript decompilation are also not integrated. Ren'Py RPA/RPYC writing is not yet supported. Detection of an archive is not the same as support for extracting or rewriting it.

## Optional Unreal tool setup

1. Download the Windows release of [UEExtractor](https://github.com/SolicenTEAM/UEExtractor) from its official Releases page. It is a separate MIT-licensed project and is **not bundled** with GameLingo.
2. Install the .NET 10 runtime if the downloaded UEExtractor build requires it.
3. In GameLingo, choose an Unreal game, click **Set UEExtractor tool**, and select `UEExtractor.exe`.
4. Click **Extract Unreal archives**, choose an empty export folder outside the game directory, and optionally enter a known virtual localization path. Translate the extracted entries, review the Arabic column, then use **Build Unreal LOCRES** to generate `.locres` output in a new, empty folder outside the game installation.

UEExtractor may need an AES key or `.usmap` file for some games. GameLingo does not search for or download keys/mappings, and it does not alter the game's PAK/IoStore files. Always verify the target locale directory and engine compatibility before manually deploying a generated `.locres` file. UEExtractor documentation: [official README](https://github.com/SolicenTEAM/UEExtractor).

## Optional Godot tool setup

1. Download the Windows release of [Godot RE Tools (GDRE)](https://github.com/GDRETools/gdsdecomp/releases). It is a separate MIT-licensed project and is **not bundled** with GameLingo.
2. In GameLingo, choose a Godot game, click **Set Godot RE Tools**, and select `GDRE_Tools.exe`.
3. Click **Extract Godot PCK**, select a `.pck` file inside the game folder, and choose an empty export folder outside the installation.
4. GameLingo indexes supported readable files from the extracted project. Translate and export the catalog for review.

This first integration is read-only: it does not rebuild or overwrite the original PCK. The GDRE command-line interface supports extraction and recovery of PCK/EXE/APK projects, but GameLingo currently invokes only the PCK extraction command. Encrypted archives may require a key; compiled scripts and binary resources may need recovery/decompilation support not yet wired into GameLingo. See the [official GDRE CLI documentation](https://github.com/GDRETools/gdsdecomp).

## Discovery limitations

The discovery scan is bounded to avoid an unresponsive full-disk crawl. It checks a user-selected folder/drive, common install locations, and Windows uninstall records. It may miss games stored in unusual protected folders or inside deeply nested custom directories. Use Choose folder for any missed installation.

## Live overlay limitations

OCR currently samples a fixed lower-screen region. Automatic subtitle-region calibration, robust multi-monitor selection, overlay self-capture suppression, and exclusive-fullscreen validation remain in progress. OCR overlay is a fallback for games whose text cannot safely be patched.

## Translation provider

Gemini translation requires the user's API key and internet access. Model availability, quotas, and pricing are controlled by Google; unlimited free use is not guaranteed.

## Run from source

Python 3.11 is recommended.

```powershell
py -3.11 -m venv .venv
.venv\\Scripts\\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

## Build

Run BUILD_WINDOWS.bat or use GitHub Actions. The workflow runs compilation and unit tests before creating a portable Windows x64 artifact.

## Safety

GameLingo does not bypass DRM, inject into protected game processes, or redistribute proprietary game assets or fan translation patches. Back up saves separately. Use direct patching only on supported loose text files and retain the generated backup manifest.

## License

GameLingo source code is licensed under MIT. Third-party dependencies retain their own licenses; see THIRD_PARTY_NOTICES.md.
