import json
import unittest
from unittest.mock import Mock, patch

from gamelingo.translator import translate_batch, _protected_tokens
from gamelingo.extractors import extract_file


class TranslationDirectionTests(unittest.TestCase):
    @patch("gamelingo.translator.requests.post")
    def test_prompt_uses_selected_language_direction(self, post):
        response = Mock(status_code=200)
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": json.dumps([
            {"id": 0, "translation": "Open the door"}
        ])}]}}]}
        post.return_value = response
        result = translate_batch(["افتح الباب"], "test-key", source_language="Arabic", target_language="English")
        self.assertEqual(result, ["Open the door"])
        prompt = post.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"]
        self.assertIn("from Arabic into English", prompt)

    @patch("gamelingo.translator.requests.post")
    def test_rejects_missing_game_placeholders(self, post):
        response = Mock(status_code=200)
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": json.dumps([
            {"id": 0, "translation": "Hello"}
        ])}]}}]}
        post.return_value = response
        with self.assertRaisesRegex(RuntimeError, "changed protected placeholders"):
            translate_batch(["Hello, {player}!"], "test-key")

    def test_protected_tokens_support_common_game_formats(self):
        self.assertEqual(
            _protected_tokens("Hi {player} %s <b>world</b> \\N [ITEM_ID]"),
            _protected_tokens("مرحبا {player} %s <b>عالم</b> \\N [ITEM_ID]")
        )

    def test_rejects_identical_source_and_target(self):
        with self.assertRaisesRegex(ValueError, "must be different"):
            translate_batch(["Hello"], "test-key", source_language="English", target_language="English")

    def test_extracts_arabic_only_source_strings(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dialogue.json"
            path.write_text(json.dumps({"dialogue": "مرحبا بك في المدينة"}, ensure_ascii=False), encoding="utf-8")
            rows = extract_file(path, "dialogue.json")
        self.assertEqual(rows[0]["text"], "مرحبا بك في المدينة")


if __name__ == "__main__":
    unittest.main()
