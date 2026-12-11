import json
import tempfile
import unittest
from pathlib import Path
from gamelingo.extractors import extract_file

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

    def test_ass_dialogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"scene.ass"
            p.write_text("Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Hello {\\i1}world{\\i0}",encoding="utf-8")
            rows=extract_file(p,"scene.ass")
            self.assertEqual(rows[0]["text"],"Hello world")

if __name__=="__main__":
    unittest.main()
