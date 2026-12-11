# Roadmap

## Milestone 1 — Desktop extraction and translation
- [x] PySide6 desktop shell
- [x] Unity / Unreal / Godot / Ren'Py heuristic detection
- [x] 60+ engine/runtime path fingerprints with bounded ASCII/UTF-16LE binary-string evidence
- [x] Common loose-text extraction
- [x] Gemini contextual batch translation and response validation
- [x] Bidirectional English ↔ Arabic translation for file catalogs and live OCR
- [x] Protect game placeholders, markup and control tokens from accidental translation
- [x] JSON / CSV catalog export
- [x] Regression tests and Windows build workflow

## Milestone 2 — Game discovery and safe patching
- [x] Scan user-selected drives/folders for manually installed games
- [x] Check common game directories and Windows uninstall registry entries
- [x] Candidate executable identification without a launcher
- [x] Engine-aware readable and packed format inventory
- [x] Reversible exact-match JSON patching with timestamped backups
- [x] Reversible plain-text SRT/VTT subtitle patching with cue timing preservation
- [ ] Broader install discovery (Windows shortcuts, Xbox packages, portable game libraries)
- [ ] Reversible PO, SRT, VTT, ASS, INI and XML patch writers

## Milestone 3 — Engine-specific binary adapters
- [ ] Unity serialized assets and AssetBundles, with Unity version validation
- [x] Optional UEExtractor bridge: Unreal PAK/IoStore localization CSV extraction and standalone LOCRES generation
- [ ] Direct Unreal PAK/IoStore repacking and automatic locale installation, with engine/version validation
- [x] Optional GDRE integration for read-only Godot PCK extraction and catalog indexing
- [ ] Godot PCK translation patching/repacking with engine-version validation
- [ ] Ren'Py RPA/RPYC adapters
- [ ] Adapter compatibility matrix and game-specific smoke tests
- [ ] Optional PE import/metadata inspection for supported binary formats
- [ ] Patch preview, conflict detection, restore and uninstall UI

## Milestone 4 — Live translation and release quality
- [x] Basic RapidOCR + MSS live subtitle capture and Arabic overlay
- [ ] User-calibrated and automatic subtitle-region detection
- [ ] Multi-monitor support and overlay self-capture suppression
- [ ] Subtitle mode controls (translation-only / bilingual / toggle)
- [ ] Arabic shaping, font selection, RTL and line-wrapping QA
- [ ] Translation memory, editable glossary, genre and speaker context
- [ ] Offline translation engine
- [ ] Windows 10 / 11 real-game test matrix and signed installer

**Important:** a detected file extension or game engine is not considered supported extraction or patching until a real adapter and tests exist.
