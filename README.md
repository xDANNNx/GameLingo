# GameLingo

**An independent game-localization assistant for Windows 10 and Windows 11.**

GameLingo helps players and localization contributors inspect game folders, extract readable dialogue and UI strings, translate text with game-aware AI prompts, review Arabic output, and export non-destructive translation catalogs.

## Implemented in the current build

- Desktop interface built with PySide6.
- Heuristic detection for Unity, Unreal Engine, Godot, and Ren'Py.
- Text extraction from JSON, XML, SRT, VTT, ASS/SSA, PO, Ren'Py RPY, INI, properties, TOML, YAML, CSV/TSV, and plain text.
- Gemini batch translation with placeholder/markup preservation instructions, response validation, and retry handling for transient API errors.
- Live OCR subtitle mode using RapidOCR and MSS screen capture. It samples the lower 48% of the primary display, stabilizes detected text across frames, translates new text, and displays Arabic in an always-on-top overlay.
- JSON and CSV translation-catalog export.

## Important limitations

- Live OCR currently scans a fixed lower-screen region; it does **not** yet locate every game's subtitle region automatically. It may also read unrelated HUD text, and games using exclusive fullscreen or protected capture paths may not be capturable.
- OCR translation uses a user-provided Gemini API key and therefore requires an internet connection. Google controls model availability, quotas, and pricing; a permanently free or unlimited API tier is not guaranteed.
- Unity/Unreal engine detection does not mean proprietary binary containers can be unpacked. Game-specific adapters are still required for Unity serialized assets, Unreal PAK/IoStore/LOCRES, Godot PCK, and other packed formats.
- Exported catalogs are not automatically installable into every game. No game files are patched or overwritten by this version.
- Offline translation, a persistent translation memory, game-specific patch writers, and installer signing are not yet implemented.
- GameLingo does not inject into game processes, bypass DRM, or redistribute copyrighted game assets or fan translation patches.

## Run from source

Python 3.11 is recommended.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Enter a Gemini API key in the application before using either file translation or live OCR. Do not commit API keys to the repository.

## Build on Windows

Run `BUILD_WINDOWS.bat` or use the GitHub Actions workflow. The workflow runs unit tests before creating a Windows x64 build artifact.

## Development

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

## License

GameLingo source code is licensed under the MIT License. Third-party dependencies and optional integrations retain their own licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
