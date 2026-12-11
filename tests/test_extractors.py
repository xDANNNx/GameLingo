import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from gamelingo.extractors import extract_file, extract_folder
from gamelingo.translator import translate_batch


class ExtractorTests(unittest.TestCase):
    def write(self, tmp, name, content):
        p=Path(tmp)/name
        p.write_text(content,encoding="utf-8")
        return p

    def test_json_nested_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"strings.json",json.dumps({"dialogue":{"greeting":"Hello, traveler!"}}))
            rows=extract_file(p,"strings.json")
            self.assertEqual(rows[0]["key"],"dialogue.greeting")
            self.assertEqual(rows[0]["text"],"Hello, traveler!")

    def test_srt_subtitle(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"scene.srt","1\\n00:00:01,000 --> 00:00:02,000\\nHello there!\\n")
            self.assertEqual(extract_file(p,"scene.srt")[0]["text"],"Hello there!")

    def test_po_msgid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"game.po",'msgid "Hello there"\\nmsgstr ""\\n')
            self.assertEqual(extract_file(p,"game.po")[0]["text"],"Hello there")

    def test_po_multiline_msgid_and_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"game.po",'msgctxt "intro"\\nmsgid "Hello " \\n"traveler"\\nmsgstr ""\\n')
            row=extract_file(p,"game.po")[0]
            self.assertEqual(row["key"],"intro")
            self.assertEqual(row["text"],"Hello traveler")

    def test_ass_dialogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"scene.ass","Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Hello {\\\\i1}world{\\\\i0}")
            self.assertEqual(extract_file(p,"scene.ass")[0]["text"],"Hello world")

    def test_csv_uses_text_and_key_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"strings.csv",'id,text\\nwelcome,"Welcome, traveler!"\\n')
            row=extract_file(p,"strings.csv")[0]
            self.assertEqual((row["key"],row["text"]),("welcome","Welcome, traveler!"))

    def test_apple_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"Localizable.strings",'"welcome" = "Welcome, traveler!";')
            row=extract_file(p,"Localizable.strings")[0]
            self.assertEqual((row["key"],row["text"]),("welcome","Welcome, traveler!"))

    def test_folder_rejects_non_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                extract_folder(Path(tmp)/"missing")


class TranslatorTests(unittest.TestCase):
    def test_requires_api_key(self):
        with self.assertRaises(ValueError):
            translate_batch(["Hello"], "")

    @patch("gamelingo.translator.requests.post")
    def test_batch_response_order_is_preserved(self, post):
        response=Mock(status_code=200)
        response.json.return_value={"candidates":[{"content":{"parts":[{"text":json.dumps([
            {"id":1,"translation":"مرحبا بك"},{"id":0,"translation":"أهلاً"}
        ],ensure_ascii=False)}]}}]}
        post.return_value=response
        self.assertEqual(translate_batch(["Hi","Welcome"],"test-key"),["أهلاً","مرحبا بك"])

    @patch("gamelingo.translator.requests.post")
    def test_missing_translation_id_fails(self, post):
        response=Mock(status_code=200)
        response.json.return_value={"candidates":[{"content":{"parts":[{"text":'[{"id":0,"translation":"أهلاً"}]'}]}}]}
        post.return_value=response
        with self.assertRaisesRegex(RuntimeError,"omitted batch entries"):
            translate_batch(["Hi","Welcome"],"test-key")

    def test_rejects_invalid_model(self):
        with self.assertRaises(ValueError):
            translate_batch(["Hello"],"test-key","../invalid")


if __name__=="__main__":
    unittest.main()
