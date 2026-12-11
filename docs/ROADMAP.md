# Roadmap

## Milestone 1 — Desktop extraction and AI translation
- [x] Windows desktop shell and visual identity direction
- [x] Heuristic engine detection (Unity / Unreal / Godot / Ren'Py)
- [x] Common text-file extraction, including Ren'Py RPY and gettext PO
- [x] Gemini contextual batch translation with response validation and transient-error retries
- [x] JSON / CSV catalog export without changing game files
- [x] Extractor and translator regression tests
- [x] Unit-test workflow completed successfully on GitHub Actions
- [ ] Windows packaging build verification

## Milestone 2 — Live subtitle translation (early implementation)
- [x] Basic screen capture from the lower 48% of the primary display
- [x] OCR subtitle text stabilization across frames
- [x] Arabic always-on-top translation overlay
- [ ] User-calibrated capture region and automatic subtitle-region detection
- [ ] Source/translation/toggle display modes and overlay self-capture suppression
- [ ] Multi-monitor and exclusive-fullscreen behavior validation
- [ ] Real-game OCR accuracy and performance testing

## Milestone 3 — Engine-specific adapters
- [ ] Unity serialized assets and localization tables
- [ ] Unreal LOCRES and compatible PAK/IoStore workflows
- [ ] Godot PCK and other packed-format support
- [ ] Game/version compatibility checks
- [ ] Reversible patch generation, backups, and uninstall

## Milestone 4 — Release quality
- [ ] Windows 10 and Windows 11 test matrix
- [ ] Signed installer / portable release packaging
- [ ] Arabic font coverage, shaping, line wrapping, and RTL QA
- [ ] Glossary, speaker identity, genre/context profiles, and translation review
- [ ] Offline translation option and local translation memory
