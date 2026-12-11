# Roadmap

## Milestone 1 — Desktop extraction and AI translation
- [x] Windows desktop shell and visual identity direction
- [x] Heuristic engine detection (Unity / Unreal / Godot / Ren'Py)
- [x] Common text-file extraction
- [x] Gemini contextual batch translation
- [x] JSON / CSV catalog export without changing game files
- [x] Initial extractor regression tests
- [ ] Confirm CI results on GitHub Actions

## Milestone 2 — Live subtitle translation
- [ ] OCR capture-region calibration and automatic subtitle-region proposal
- [ ] Overlay with source/translation display modes
- [ ] Avoid OCR feedback from the overlay itself
- [ ] Multi-monitor and fullscreen behavior validation

## Milestone 3 — Engine-specific adapters
- [ ] Unity serialized assets and localization tables
- [ ] Unreal LOCRES and compatible PAK/IoStore workflows
- [ ] Game/version compatibility checks
- [ ] Reversible patch generation, backups, and uninstall

## Milestone 4 — Release quality
- [ ] Windows 10 and Windows 11 test matrix
- [ ] Signed installer / portable release packaging
- [ ] Arabic font coverage, shaping, line wrapping, and RTL QA
- [ ] Glossary, speaker identity, genre/context profiles, and translation review
