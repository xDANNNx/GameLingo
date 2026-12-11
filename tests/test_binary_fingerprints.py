import tempfile
import unittest
from pathlib import Path

from gamelingo.binary_fingerprints import scan_binary_fingerprints
from gamelingo.engine_detection import detect_engine


class BinaryFingerprintTests(unittest.TestCase):
    def test_detects_ascii_engine_marker_inside_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "MysteryGame.exe").write_bytes(
                b"MZ" + b"\x00" * 128 + b"UnityPlayer runtime bootstrap"
            )
            result = detect_engine(root)
            self.assertEqual(result["engine"], "Unity")
            self.assertTrue(any("binary string" in item for item in result["evidence"]))

    def test_detects_utf16le_engine_marker_inside_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "game.dll").write_bytes(
                b"MZ" + b"\x00" * 128 + "Godot Engine v4".encode("utf-16le")
            )
            result = detect_engine(root)
            self.assertEqual(result["engine"], "Godot")
            self.assertTrue(any("godot engine" in item.casefold() for item in result["evidence"]))

    def test_middleware_strings_do_not_become_engine_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "audio.dll").write_bytes(
                b"MZ" + b"\x00" * 128 + b"FMOD Studio Wwise Bink Steamworks"
            )
            result = detect_engine(root)
            self.assertEqual(result["engine"], "Unknown / proprietary")

    def test_respects_file_count_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for index in range(5):
                (root / f"part{index}.dll").write_bytes(
                    b"MZ" + b"\x00" * 128 + b"Unreal Engine FEngineLoop"
                )
            result = scan_binary_fingerprints(root, max_files=2)
            self.assertLessEqual(sum(item["binary_signals"] for item in result), 4)

    def test_respects_total_byte_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "game.exe").write_bytes(b"MZ" + b"X" * 100 + b"UnityPlayer" + b"X" * 10000)
            result = scan_binary_fingerprints(root, max_total_bytes=64, head_bytes=32, tail_bytes=32)
            self.assertEqual(result, [])

    def test_handles_missing_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = scan_binary_fingerprints(Path(tmp) / "missing")
            self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
