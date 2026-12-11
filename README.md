# GameLingo

**A context-aware game localization toolkit for Windows 10 and Windows 11.**

GameLingo is an independent desktop application intended to help players and localization contributors inspect game files, extract readable dialogue and UI strings, translate them with AI-assisted game context, review Arabic output, and export safe translation catalogs.

## Project status

This repository is being initialized. The first milestone focuses on a reliable, non-destructive desktop workflow:

1. Detect common game engines from installation-folder indicators.
2. Extract readable localization text from common text-based formats.
3. Translate batches with a user-provided Gemini API key while preserving placeholders and markup.
4. Review source and target strings before export.
5. Export a translation catalog without overwriting original game files.

A live subtitle OCR overlay is planned as an experimental feature. Its screen-region detection and behavior vary by game, display mode, and subtitle placement.

## Important limitations

- Unity and Unreal engine detection does not mean every proprietary binary asset container can be unpacked. Game-specific adapters are required for formats such as Unity serialized assets, Unreal PAK/IoStore, and LOCRES.
- The export catalog is not automatically installable into every game. A verified engine/version-specific writer is required before patching game files.
- GameLingo does not inject into game processes, bypass DRM, or redistribute copyrighted game assets or fan translation patches.
- Gemini API access is subject to Google's current free-tier quotas and terms. Users provide their own API key.
- API keys must never be committed to this repository.

## Planned stack

- Python 3.11+
- PySide6 desktop UI
- Gemini API for contextual translation
- RapidOCR for optional live subtitle OCR
- SQLite translation memory/cache
- GitHub Actions Windows x64 build

## Development

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for setup and contribution notes.

## License

GameLingo source code is licensed under the MIT License. Third-party dependencies and optional integrations retain their own licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
