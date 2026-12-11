# GameLingo

**An independent game-localization assistant for Windows 10 and Windows 11.**

GameLingo discovers likely game installations, including manually copied games outside Steam or other launchers; inspects engine and file signatures; extracts readable strings; translates them with game-aware AI; and provides reversible patching for loose JSON and plain-text SRT/VTT subtitle files.

## Implemented

- PySide6 desktop application.
- Manual game discovery from a user-selected drive/folder, common game directories, and Windows uninstall registry entries.
- Candidate executable detection without requiring Steam, Epic, GOG, or another launcher.
- Heuristic engine identification for Unity, Unreal Engine, Godot, and Ren'Py.
- Engine-aware readable/packed format inventory.
- UnityPy integration to extract readable Unity `TextAsset.m_Script` strings from `.assets`, `.bundle`, `.resource`, and `.ress` containers into the translation catalog.
- Text extraction from JSON, XML, SRT, VTT, ASS/SSA, PO, Ren'Py RPY, INI, properties, TOML, CSV/TSV, and plain text.
- Gemini contextual batch translation with response validation and retry handling.
- Reversible direct patching for loose JSON entries and plain-text SRT/VTT subtitle cues when extracted source text still matches exactly. Cue timing is retained; inline-markup cues are skipped. Timestamped backups and a manifest are created.
- Live OCR subtitle overlay using RapidOCR and MSS.
- JSON and CSV translation-catalog export.

## Direct game modification: supported scope

Direct in-place translation currently supports **loose JSON files and plain-text SRT/VTT subtitles**. Other extracted formats remain catalog/overlay-only until dedicated safe writers are added. GameLingo backs up each original file before writing and records a restoration manifest. If the original text no longer matches, the entry is skipped; unsupported formats are never rewritten.

Unity `TextAsset` extraction is available through **Extract Unity assets**. It is read-only and catalog-only; translations are not written back into Unity bundles. The app does not yet install translations directly into Unity serialized assets/AssetBundles, Unreal PAK/IoStore/LOCRES, Godot PCK, Ren'Py RPA/RPYC, proprietary archives, or encrypted/compressed game containers. Those require engine/version-specific adapters and format validation. Detection of an archive is not the same as support for extracting or rewriting it.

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
