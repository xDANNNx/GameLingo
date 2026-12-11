import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from gamelingo.extractors import extract_file, extract_folder
from gamelingo.translator import translate_batch
from gamelingo.discovery import _engine_for, discover_games
from gamelingo.engine_detection import detect_engine
from gamelingo.adapters import profile_for
from gamelingo.patcher import create_json_patch, create_subtitle_patch, restore_patch
from gamelingo.unity_adapter import extract_unity_text_assets
from gamelingo.unreal_adapter import extract_unreal_localization, build_unreal_locres
from gamelingo.godot_adapter import extract_godot_pck


class ExtractorTests(unittest.TestCase):
    def write(self,tmp,name,content):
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
            p=self.write(tmp,"scene.srt","1\n00:00:01,000 --> 00:00:02,000\nHello there!\n")
            self.assertEqual(extract_file(p,"scene.srt")[0]["text"],"Hello there!")


    def test_vtt_cue_identifier_is_not_extracted_as_dialogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            nl=chr(10)
            source="WEBVTT"+nl+nl+"intro-scene"+nl+"00:00:01.000 --> 00:00:02.000"+nl+"Welcome back!"+nl
            p=self.write(tmp,"scene.vtt",source)
            rows=extract_file(p,"scene.vtt")
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["text"],"Welcome back!")

    def test_po_msgid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"game.po",'msgid "Hello there"\nmsgstr ""\n')
            self.assertEqual(extract_file(p,"game.po")[0]["text"],"Hello there")

    def test_po_multiline_msgid_and_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"game.po",'msgctxt "intro"\nmsgid "Hello "\n"traveler"\nmsgstr ""\n')
            row=extract_file(p,"game.po")[0]
            self.assertEqual(row["key"],"intro")
            self.assertEqual(row["text"],"Hello traveler")

    def test_ass_dialogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"scene.ass","Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Hello {\\i1}world{\\i0}")
            self.assertEqual(extract_file(p,"scene.ass")[0]["text"],"Hello world")

    def test_csv_uses_text_and_key_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"strings.csv",'id,text\nwelcome,"Welcome, traveler!"\n')
            row=extract_file(p,"strings.csv")[0]
            self.assertEqual((row["key"],row["text"]),("welcome","Welcome, traveler!"))

    def test_apple_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.write(tmp,"Localizable.strings",'"welcome" = "Welcome, traveler!";')
            row=extract_file(p,"Localizable.strings")[0]
            self.assertEqual((row["key"],row["text"]),("welcome","Welcome, traveler!"))


    def test_godot_translation_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            source='var line = tr("The gate is locked.")' + "\n"
            p=self.write(tmp,"dialogue.gd",source)
            rows=extract_file(p,"dialogue.gd")
            self.assertEqual(rows[0]["text"],"The gate is locked.")

    def test_godot_scene_ui_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            source="\n".join(['[node name="StartButton"]','text = "Start Adventure"','tooltip_text = "Begin a new game"'])
            p=self.write(tmp,"menu.tscn",source)
            rows=extract_file(p,"menu.tscn")
            self.assertEqual([r["text"] for r in rows],["Start Adventure","Begin a new game"])

    def test_folder_rejects_non_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                extract_folder(Path(tmp)/"missing")



class UnityAdapterTests(unittest.TestCase):
    def test_extracts_textasset_without_modifying_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            asset_file=root/"sharedassets0.assets"
            asset_file.write_bytes(b"fixture")
            class FakeAsset:
                m_Name="Dialogue"
                m_Script="Welcome to the forgotten kingdom."
            class FakeObject:
                type=type("Type",(),{"name":"TextAsset"})()
                path_id=42
                def parse_as_object(self):
                    return FakeAsset()
            fake_module=Mock()
            fake_module.load.return_value=type("Env",(),{"objects":[FakeObject()]})()
            with patch.dict("sys.modules",{"UnityPy":fake_module}):
                rows=extract_unity_text_assets(root)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["text"],"Welcome to the forgotten kingdom.")
            self.assertEqual(rows[0]["source_format"],"unity_textasset")
            self.assertEqual(asset_file.read_bytes(),b"fixture")

    def test_missing_unitypy_reports_install_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict("sys.modules",{"UnityPy":None}):
                with self.assertRaisesRegex(RuntimeError,"UnityPy==1.25.0"):
                    extract_unity_text_assets(tmp)


class TranslatorTests(unittest.TestCase):
    def test_requires_api_key(self):
        with self.assertRaises(ValueError):
            translate_batch(["Hello"],"")

    @patch("gamelingo.translator.requests.post")
    def test_batch_response_order_is_preserved(self,post):
        response=Mock(status_code=200)
        response.json.return_value={"candidates":[{"content":{"parts":[{"text":json.dumps([
            {"id":1,"translation":"مرحبا بك"},{"id":0,"translation":"أهلاً"}
        ],ensure_ascii=False)}]}}]}
        post.return_value=response
        self.assertEqual(translate_batch(["Hi","Welcome"],"test-key"),["أهلاً","مرحبا بك"])

    @patch("gamelingo.translator.requests.post")
    def test_missing_translation_id_fails(self,post):
        response=Mock(status_code=200)
        response.json.return_value={"candidates":[{"content":{"parts":[{"text":'[{"id":0,"translation":"أهلاً"}]'}]}}]}
        post.return_value=response
        with self.assertRaisesRegex(RuntimeError,"omitted batch entries"):
            translate_batch(["Hi","Welcome"],"test-key")

    def test_rejects_invalid_model(self):
        with self.assertRaises(ValueError):
            translate_batch(["Hello"],"test-key","../invalid")


class DiscoveryTests(unittest.TestCase):
    def test_detect_unity_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"UnityPlayer.dll").write_bytes(b"")
            (root/"Example_Data").mkdir()
            self.assertEqual(_engine_for(root),"Unity")

    def test_unknown_profile_is_safe_generic(self):
        self.assertIn(".json",profile_for("not-known")["readable"])

    def test_selected_manual_install_is_discovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"MyGame"
            root.mkdir()
            (root/"game.exe").write_bytes(b"x"*200000)
            (root/"UnityPlayer.dll").write_bytes(b"")
            results=discover_games([root],max_directories=50,max_depth=2)
            self.assertTrue(any(Path(x["path"])==root for x in results))


class EngineFingerprintTests(unittest.TestCase):
    def detect(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for relative in files:
                target=root/relative
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(b"fingerprint")
            return detect_engine(root)

    def test_detects_major_engines_from_nested_signatures(self):
        cases=[
            (["Binaries/Win64/Game-Win64-Shipping.exe","Content/Paks/game.pak"],"Unreal Engine"),
            (["Game_Data/Managed/Assembly-CSharp.dll","UnityPlayer.dll"],"Unity"),
            (["data.pck","project.godot"],"Godot"),
            (["renpy/__init__.py","game/script.rpyc"],"Ren'Py"),
            (["data.win","options.ini"],"GameMaker"),
            (["www/js/rpg_core.js","www/data/system.json"],"RPG Maker MV/MZ"),
            (["Game.rgss3a","RGSS301.dll"],"RPG Maker VX/Ace/XP"),
            (["data/Win64/cas_01.cas","Data/Win64/initfs_Win64"],"Frostbite"),
            (["re_chunk_000.pak"],"RE Engine"),
            (["x64a.rpf","update/update.rpf"],"RAGE"),
            (["gameinfo.txt","hl2.exe"],"Source Engine"),
            (["acsetup.cfg","ac2game.dat"],"Adventure Game Studio"),
            (["data.xp3","krkr.exe"],"KiriKiri"),
            (["mmf2.dll"],"Clickteam Fusion"),
            (["gdjs-evt-tools.js","game.json"],"GDevelop"),
            (["tyrano.js","data/scenario/scene1.ks"],"TyranoBuilder"),
            (["resources/app.asar","electron.exe"],"Electron wrapper"),
        ]
        for files,expected in cases:
            with self.subTest(engine=expected):
                result=self.detect(files)
                self.assertEqual(result["engine"],expected)
                self.assertGreater(result["confidence"],0)
                self.assertTrue(result["evidence"])

    def test_unknown_proprietary_build_is_not_guessed(self):
        result=self.detect(["game.exe","Data/custom_001.bin","Assets/packed_02.dat"])
        self.assertEqual(result["engine"],"Unknown / proprietary")
        self.assertEqual(result["confidence"],0)

    def test_reports_multiple_candidates_and_evidence(self):
        result=self.detect(["UnityPlayer.dll","Game_Data/Managed/Assembly-CSharp.dll",
                            "Content/Paks/game.pak","Binaries/Win64/Game-Win64-Shipping.exe"])
        detected={x["engine"] for x in result["candidates"]}
        self.assertIn("Unity",detected)
        self.assertIn("Unreal Engine",detected)
        self.assertGreaterEqual(len(result["candidates"]),2)

    def test_weak_single_hint_does_not_claim_engine(self):
        result=self.detect(["options.ini"])
        self.assertEqual(result["engine"],"Unknown / proprietary")



class PatcherTests(unittest.TestCase):
    def test_json_patch_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"game"
            game.mkdir()
            file=game/"strings.json"
            file.write_text(json.dumps({"menu":{"start":"Start Game"}}),encoding="utf-8")
            records=[{"file":"strings.json","key":"menu.start","text":"Start Game"}]
            manifest=create_json_patch(game,records,{0:"ابدأ اللعبة"},root/"backups")
            self.assertEqual(json.loads(file.read_text())["menu"]["start"],"ابدأ اللعبة")
            restore_patch(manifest["manifest_path"])
            self.assertEqual(json.loads(file.read_text())["menu"]["start"],"Start Game")

    def test_restore_rejects_backup_outside_manifest_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"game"
            game.mkdir()
            target=game/"strings.json"
            target.write_text('{"hello":"مرحبا"}',encoding="utf-8")
            outside=root/"outside.json"
            outside.write_text('{"hello":"Hello"}',encoding="utf-8")
            backup_folder=root/"backup-session"
            backup_folder.mkdir()
            manifest=backup_folder/"manifest.json"
            manifest.write_text(json.dumps({"game_root":str(game),"changes":[{"file":"strings.json","backup":str(outside)}]}),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"outside its own backup folder"):
                restore_patch(manifest)


    def test_srt_patch_preserves_timing_and_restores(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"game"
            root.mkdir()
            file=root/"subtitles.srt"
            crlf=chr(13)+chr(10)
            original="1"+crlf+"00:00:01,000 --> 00:00:02,000"+crlf+"Hello there!"+crlf+crlf
            file.write_bytes(original.encode("utf-8"))
            records=[{"file":"subtitles.srt","key":"subtitle:0","text":"Hello there!"}]
            manifest=create_subtitle_patch(root,records,{0:"مرحباً بك!"})
            changed=file.read_text(encoding="utf-8")
            self.assertIn("00:00:01,000 --> 00:00:02,000",changed)
            self.assertIn("مرحباً بك!",changed)
            restore_patch(manifest["manifest_path"])
            self.assertEqual(file.read_bytes(),original.encode("utf-8"))


    def test_vtt_cue_identifier_is_preserved_when_patching(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            file=root/"scene.vtt"
            nl=chr(10)
            original="WEBVTT"+nl+nl+"intro-scene"+nl+"00:00:01.000 --> 00:00:02.000"+nl+"Welcome back!"+nl
            file.write_text(original,encoding="utf-8")
            records=[{"file":"scene.vtt","key":"subtitle:1","text":"Welcome back!"}]
            manifest=create_subtitle_patch(root,records,{0:"أهلاً بعودتك!"})
            changed=file.read_text(encoding="utf-8")
            self.assertIn("intro-scene",changed)
            self.assertIn("00:00:01.000 --> 00:00:02.000",changed)
            self.assertIn("أهلاً بعودتك!",changed)
            restore_patch(manifest["manifest_path"])
            self.assertEqual(file.read_text(encoding="utf-8"),original)

    def test_srt_patch_skips_changed_source_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            file=root/"subtitles.srt"
            nl=chr(10)
            file.write_text("1"+nl+"00:00:01,000 --> 00:00:02,000"+nl+"Different text"+nl,encoding="utf-8")
            before=file.read_bytes()
            records=[{"file":"subtitles.srt","key":"subtitle:0","text":"Original text"}]
            with self.assertRaisesRegex(ValueError,"No plain-text SRT/VTT"):
                create_subtitle_patch(root,records,{0:"النص المترجم"})
            self.assertEqual(file.read_bytes(),before)

    def test_vtt_markup_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            file=root/"subtitles.vtt"
            nl=chr(10)
            original="WEBVTT"+nl+nl+"00:00:01.000 --> 00:00:02.000"+nl+"<i>Hello there</i>"+nl
            file.write_text(original,encoding="utf-8")
            records=[{"file":"subtitles.vtt","key":"subtitle:1","text":"<i>Hello there</i>"}]
            with self.assertRaisesRegex(ValueError,"No plain-text SRT/VTT"):
                create_subtitle_patch(root,records,{0:"مرحباً"})
            self.assertEqual(file.read_text(encoding="utf-8"),original)

    def test_mismatched_source_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            game=Path(tmp)
            file=game/"strings.json"
            file.write_text('{"hello":"Changed"}',encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"No supported JSON"):
                create_json_patch(game,[{"file":"strings.json","key":"hello","text":"Original"}],{0:"مرحبا"})
            self.assertEqual(json.loads(file.read_text())["hello"],"Changed")


class UnrealAdapterTests(unittest.TestCase):
    def _tool(self, root):
        tool=root/"UEExtractor.exe"
        tool.write_bytes(b"fixture executable")
        return tool

    def test_extracts_locres_csv_and_uses_safe_output_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"game"
            game.mkdir()
            tool=self._tool(root)
            output=root/"exports"
            def fake_run(command, **kwargs):
                (output/"Game_locres.csv").write_text(
                    "key,source,Translation\n"+"A"*32+",Open the gate.,\n",
                    encoding="utf-8",
                )
                return Mock(returncode=0,stdout="done",stderr="")
            with patch("gamelingo.unreal_adapter.subprocess.run",side_effect=fake_run) as run:
                result=extract_unreal_localization(game,tool,output,"Content/Localization")
            self.assertEqual(len(result["records"]),1)
            self.assertEqual(result["records"][0]["text"],"Open the gate.")
            self.assertEqual(result["records"][0]["source_format"],"unreal_locres_csv")
            command=run.call_args.args[0]
            self.assertIn("--read-locres",command)
            self.assertIn("--auto-exit",command)
            self.assertIn("--path=Content/Localization",command)
            self.assertTrue(command[2].endswith(os.sep))

    def test_rejects_export_inside_game_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"game"
            game.mkdir()
            tool=self._tool(root)
            with self.assertRaisesRegex(ValueError,"outside the game installation"):
                extract_unreal_localization(game,tool,game/"exports")

    def test_builds_locres_from_translated_csv_without_losing_other_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            tool=self._tool(root)
            source=root/"Game.csv"
            source.write_text(
                "key,source,Translation,hash\n"+"A"*32+",Open the gate.,,hash-1\n",
                encoding="utf-8",
            )
            records=[{
                "file":str(source),"key":"A"*32,"text":"Open the gate.",
                "source_format":"unreal_locres_csv","unreal_csv":str(source),"unreal_game_root":str(root/"game"),"unreal_row":0,
            }]
            def fake_run(command, **kwargs):
                Path(command[2]).write_bytes(b"locres-output")
                return Mock(returncode=0,stdout="written",stderr="")
            with patch("gamelingo.unreal_adapter.subprocess.run",side_effect=fake_run) as run:
                outputs=build_unreal_locres(tool,records,{0:"افتح البوابة."},root/"out")
            self.assertEqual(len(outputs),1)
            self.assertTrue(Path(outputs[0]["locres"]).is_file())
            translated=Path(outputs[0]["csv"]).read_text(encoding="utf-8-sig")
            self.assertIn("افتح البوابة.",translated)
            self.assertIn("hash-1",translated)
            self.assertEqual(run.call_args.args[0][1],outputs[0]["csv"])


    def test_rejects_locres_output_inside_original_game(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"game"
            game.mkdir()
            tool=self._tool(root)
            source=root/"Game.csv"
            source.write_text("key,source,Translation\n"+"A"*32+",Open the gate.,\n",encoding="utf-8")
            records=[{
                "file":str(source),"key":"A"*32,"text":"Open the gate.",
                "source_format":"unreal_locres_csv","unreal_csv":str(source),
                "unreal_game_root":str(game),"unreal_row":0,
            }]
            with self.assertRaisesRegex(ValueError,"outside the original game installation"):
                build_unreal_locres(tool,records,{0:"افتح البوابة."},game/"Localization")

    def test_skips_stale_csv_source_instead_of_building(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            tool=self._tool(root)
            source=root/"Game.csv"
            source.write_text("key,source,Translation\n"+"A"*32+",Changed source.,\n",encoding="utf-8")
            records=[{
                "file":str(source),"key":"A"*32,"text":"Original source.",
                "source_format":"unreal_locres_csv","unreal_csv":str(source),"unreal_row":0,
            }]
            with self.assertRaisesRegex(ValueError,"No translated Unreal"):
                build_unreal_locres(tool,records,{0:"ترجمة"},root/"out")



class GodotAdapterTests(unittest.TestCase):
    def test_extracts_pck_into_external_folder_and_indexes_godot_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"game"
            game.mkdir()
            pck=game/"data.pck"
            pck.write_bytes(b"pck-fixture")
            tool=root/"GDRE_Tools.exe"
            tool.write_bytes(b"fixture executable")
            output=root/"extracted"
            def fake_run(command, **kwargs):
                script=output/"scripts"
                script.mkdir(parents=True)
                (script/"dialogue.gd").write_text(
                    'var line = tr("The bridge is broken.")\n',
                    encoding="utf-8",
                )
                return Mock(returncode=0,stdout="PCK extracted",stderr="")
            with patch("gamelingo.godot_adapter.subprocess.run",side_effect=fake_run) as run:
                result=extract_godot_pck(game,pck,tool,output)
            self.assertEqual(len(result["records"]),1)
            row=result["records"][0]
            self.assertEqual(row["text"],"The bridge is broken.")
            self.assertEqual(row["source_format"],"godot_pck_extracted")
            self.assertEqual(row["godot_internal_path"],"res://scripts/dialogue.gd")
            command=run.call_args.args[0]
            self.assertIn("--headless",command)
            self.assertIn(f"--extract={pck.resolve()}",command)
            self.assertIn(f"--output={output.resolve()}",command)
            self.assertFalse(run.call_args.kwargs["shell"])

    def test_rejects_godot_export_inside_game_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"game"
            game.mkdir()
            pck=game/"data.pck"
            pck.write_bytes(b"fixture")
            tool=root/"GDRE_Tools.exe"
            tool.write_bytes(b"fixture")
            with self.assertRaisesRegex(ValueError,"outside the game installation"):
                extract_godot_pck(game,pck,tool,game/"extract")

    def test_rejects_pck_outside_selected_game(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"game"
            game.mkdir()
            pck=root/"outside.pck"
            pck.write_bytes(b"fixture")
            tool=root/"GDRE_Tools.exe"
            tool.write_bytes(b"fixture")
            with self.assertRaisesRegex(ValueError,"located inside"):
                extract_godot_pck(game,pck,tool,root/"out")



if __name__=="__main__":
    unittest.main()
