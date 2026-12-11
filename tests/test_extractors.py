import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from gamelingo.extractors import extract_file
from gamelingo.translator import translate_batch, _response_json


class ExtractorTests(unittest.TestCase):
    def test_json_nested_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"strings.json"
            p.write_text(json.dumps({"dialogue":{"greeting":"Hello, traveler!"}}),encoding="utf-8")
            rows=extract_file(p,"strings.json")
            self.assertEqual(rows[0]["key"],"dialogue.greeting")
            self.assertEqual(rows[0]["text"],"Hello, traveler!")

    def test_srt_subtitle(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"scene.srt"
            p.write_text("1\n00:00:01,000 --> 00:00:02,000\nHello there!\n",encoding="utf-8")
            rows=extract_file(p,"scene.srt")
            self.assertEqual(rows[0]["text"],"Hello there!")

    def test_po_msgid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"game.po"
            p.write_text('msgid "Hello there"\nmsgstr ""\n',encoding="utf-8")
            rows=extract_file(p,"game.po")
            self.assertEqual(rows[0]["text"],"Hello there")

    def test_ass_dialogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"scene.ass"
            p.write_text("Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Hello {\\i1}world{\\i0}",encoding="utf-8")
            rows=extract_file(p,"scene.ass")
            self.assertEqual(rows[0]["text"],"Hello world")


class TranslatorTests(unittest.TestCase):
    def test_requires_api_key(self):
        with self.assertRaises(ValueError):
            translate_batch(["Hello"], "")

    @patch("gamelingo.translator.requests.post")
    def test_batch_response_order_is_preserved(self, post):
        response = Mock(status_code=200)
        response.json.return_value = {"candidates":[{"content":{"parts":[{"text":json.dumps([
            {"id":1,"translation":"مرحبا بك"},{"id":0,"translation":"أهلاً"}
        ],ensure_ascii=False)}]}}]}
        post.return_value = response
        self.assertEqual(translate_batch(["Hi","Welcome"],"test-key"),["أهلاً","مرحبا بك"])

    @patch("gamelingo.translator.requests.post")
    def test_missing_translation_id_fails(self, post):
        response = Mock(status_code=200)
        response.json.return_value = {"candidates":[{"content":{"parts":[{"text":'[{"id":0,"translation":"أهلاً"}]'}]}}]}
        post.return_value = response
        with self.assertRaisesRegex(RuntimeError, "omitted batch entries"):
            translate_batch(["Hi","Welcome"],"test-key")

    def test_rejects_invalid_model(self):
        with self.assertRaises(ValueError):
            translate_batch(["Hello"], "test-key", "../invalid")


if __name__=="__main__":
    unittest.main()
