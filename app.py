import sys
import keyring
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,
 QLabel,QPushButton,QFileDialog,QLineEdit,QTableWidget,QTableWidgetItem,QHeaderView,
 QMessageBox,QProgressBar,QFrame,QFormLayout,QInputDialog,QGridLayout,QComboBox)
from gamelingo.scanner import inspect_game
from gamelingo.discovery import discover_games
from gamelingo.extractors import extract_folder
from gamelingo.unity_adapter import extract_unity_text_assets
from gamelingo.translator import translate_batch
from gamelingo.exporter import export_catalog
from gamelingo.patcher import create_json_patch, create_subtitle_patch, restore_patch
from gamelingo.unreal_adapter import extract_unreal_localization, build_unreal_locres
from gamelingo.godot_adapter import extract_godot_pck
from gamelingo.overlay import OCRTranslationWorker, SubtitleOverlay

STYLE = """
QWidget { background:#0b1020; color:#e8ecf5; font-family:'Segoe UI'; font-size:10pt; }
QFrame#panel { background:#121c31; border:1px solid #293752; border-radius:14px; }
QLabel#brand { font-size:25pt; font-weight:800; color:#fff; }
QLabel#muted { color:#92a1bc; }
QPushButton { background:#7657f6; color:white; border:0; border-radius:9px; padding:10px 16px; font-weight:600; }
QPushButton:hover { background:#8b72ff; }
QPushButton:disabled { background:#35415b; color:#8490a7; }
QLineEdit { background:#0e1729; color:#fff; border:1px solid #33415f; border-radius:8px; padding:10px; }
QTableWidget { background:#0e1729; border:1px solid #293752; gridline-color:#1e2a42; }
QHeaderView::section { background:#17233a; color:#b7c4da; padding:8px; border:0; }
QProgressBar { background:#17233a; border:0; border-radius:5px; height:8px; }
QProgressBar::chunk { background:#8b72ff; border-radius:5px; }
"""

class Task(QThread):
    done = Signal(object)
    failed = Signal(str)
    def __init__(self, fn, *args):
        super().__init__(); self.fn=fn; self.args=args
    def run(self):
        try: self.done.emit(self.fn(*self.args))
        except Exception as e: self.failed.emit(str(e))

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GameLingo 0.8.0")
        self.resize(1180,790); self.setMinimumSize(900,620)
        self.game_path=None; self.game_info={}; self.records=[]; self.translations={}
        self.unreal_extractor_path=None; self.unreal_csv_files=[]; self.gdre_tool_path=None
        self.task=None; self.ocr_worker=None; self.overlay=None
        root=QWidget(); self.setCentralWidget(root)
        layout=QVBoxLayout(root); layout.setContentsMargins(26,22,26,22); layout.setSpacing(14)
        brand=QLabel("◈  GameLingo  ·  0.8.0"); brand.setObjectName("brand"); layout.addWidget(brand)
        subtitle=QLabel("GAME LOCALIZATION STUDIO  ·  WINDOWS 10 / 11")
        subtitle.setObjectName("muted"); layout.addWidget(subtitle)
        panel=QFrame(); panel.setObjectName("panel"); p=QVBoxLayout(panel); p.setContentsMargins(18,16,18,16)
        self.game_label=QLabel("No game folder selected"); self.game_label.setStyleSheet("font-size:13pt;font-weight:700")
        p.addWidget(self.game_label)
        self.engine_label=QLabel("Select a folder, or scan a drive for manually installed games.")
        self.engine_label.setObjectName("muted"); p.addWidget(self.engine_label)
        actions=[
            ("Find installed games",self.find_games),
            ("Choose folder",self.choose_folder),
            ("Scan dialogue",self.scan),
            ("Extract Unity assets",self.scan_unity_assets),
            ("Translate files",self.translate),
            ("Install JSON translation",self.install_json),
            ("Install SRT/VTT subtitles",self.install_subtitles),
            ("Restore backup",self.restore_game_backup),
            ("Export catalog",self.export),
        ]
        action_grid=QGridLayout()
        action_grid.setHorizontalSpacing(10); action_grid.setVerticalSpacing(8)
        for index,(label,fn) in enumerate(actions):
            b=QPushButton(label); b.clicked.connect(fn)
            action_grid.addWidget(b,index//3,index%3)
        p.addLayout(action_grid)
        unreal_row=QHBoxLayout()
        unreal_actions=[
            ("Set UEExtractor tool",self.set_unreal_tool),
            ("Extract Unreal archives",self.extract_unreal_archives),
            ("Build Unreal LOCRES",self.build_unreal_translations),
        ]
        for label,fn in unreal_actions:
            b=QPushButton(label); b.clicked.connect(fn); unreal_row.addWidget(b)
        p.addLayout(unreal_row)
        godot_row=QHBoxLayout()
        godot_actions=[
            ("Set Godot RE Tools",self.set_gdre_tool),
            ("Extract Godot PCK",self.extract_godot_archive),
        ]
        for label,fn in godot_actions:
            b=QPushButton(label); b.clicked.connect(fn); godot_row.addWidget(b)
        p.addLayout(godot_row); layout.addWidget(panel)
        settings=QFrame(); settings.setObjectName("panel"); sf=QFormLayout(settings)
        self.key=QLineEdit(); self.key.setEchoMode(QLineEdit.Password); self.key.setPlaceholderText("Gemini API key — used only on this device")
        self.model=QLineEdit("gemini-2.5-flash")
        try:
            saved_key=keyring.get_password("GameLingo","Gemini")
            if saved_key:
                self.key.setText(saved_key)
        except Exception:
            pass
        key_row=QHBoxLayout()
        key_row.addWidget(self.key)
        save_key=QPushButton("Save securely")
        save_key.clicked.connect(self.save_api_key)
        key_row.addWidget(save_key)
        sf.addRow("Gemini API key",key_row); sf.addRow("Model",self.model)
        language_row=QHBoxLayout()
        self.source_language=QComboBox(); self.source_language.addItems(["English","Arabic"])
        self.target_language=QComboBox(); self.target_language.addItems(["Arabic","English"])
        language_row.addWidget(self.source_language); language_row.addWidget(QLabel("→")); language_row.addWidget(self.target_language)
        sf.addRow("Translation direction",language_row)
        live_row=QHBoxLayout()
        self.start_live=QPushButton("Start live subtitle translation")
        self.stop_live=QPushButton("Stop overlay"); self.stop_live.setEnabled(False)
        self.start_live.clicked.connect(self.start_overlay); self.stop_live.clicked.connect(self.stop_overlay)
        live_row.addWidget(self.start_live); live_row.addWidget(self.stop_live)
        sf.addRow("In-game overlay",live_row)
        self.status=QLabel("Ready"); self.status.setObjectName("muted"); sf.addRow("Status",self.status)
        self.unreal_tool_label=QLabel("Optional Unreal tool: not configured")
        self.unreal_tool_label.setObjectName("muted"); sf.addRow("Unreal adapter",self.unreal_tool_label)
        self.gdre_tool_label=QLabel("Optional Godot tool: not configured")
        self.gdre_tool_label.setObjectName("muted"); sf.addRow("Godot adapter",self.gdre_tool_label)
        layout.addWidget(settings)
        self.table=QTableWidget(0,3); self.table.setHorizontalHeaderLabels(["File / key","Source","Translation"])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        layout.addWidget(self.table,1)
        self.progress=QProgressBar(); self.progress.setRange(0,100); self.progress.setValue(0); layout.addWidget(self.progress)
        note=QLabel("Engine detection now uses a broad evidence-based fingerprint registry. A match identifies likely technology, not guaranteed translation compatibility; proprietary and modified engines may remain unknown.")
        note.setObjectName("muted"); layout.addWidget(note)

    def save_api_key(self):
        value=self.key.text().strip()
        if not value:
            QMessageBox.information(self,"API key","Enter an API key first."); return
        try:
            keyring.set_password("GameLingo","Gemini",value)
            self.status.setText("Gemini API key saved in the operating system credential store.")
            QMessageBox.information(self,"Saved","Your API key was saved using the system credential store.")
        except Exception as e:
            QMessageBox.warning(self,"Secure storage unavailable",f"Could not save the key securely: {e}")

    def set_game(self,path,extra=None):
        self.game_path=Path(path)
        self.game_info=inspect_game(self.game_path)
        if extra:
            self.game_info.update(extra)
        self.game_label.setText(self.game_info.get("name",self.game_path.name))
        exe=self.game_info.get("executable") or "not identified"
        confidence=self.game_info.get("engine_confidence",0)
        evidence=self.game_info.get("engine_evidence",[])
        candidates=self.game_info.get("engine_candidates",[])
        confidence_text=f"{confidence}% confidence" if confidence else "no reliable fingerprint"
        evidence_text=", ".join(evidence[:4]) if evidence else "No known engine signature found"
        alternatives=", ".join(
            f"{item['engine']} ({item['confidence']}%)"
            for item in candidates[1:4]
        )
        self.engine_label.setText(
            f"Engine: {self.game_info['engine']} · {confidence_text}\n"
            f"Path / binary evidence: {evidence_text}\n"
            f"Other matches: {alternatives or 'none'}\n"
            f"Text candidates: {self.game_info['text_files']} · Archives: {self.game_info['archives']} · "
            f"EXE: {Path(exe).name if exe!='not identified' else exe}"
        )
        self.records=[]; self.translations={}; self.table.setRowCount(0)

    def choose_folder(self):
        path=QFileDialog.getExistingDirectory(self,"Select game installation folder")
        if not path: return
        try: self.set_game(path)
        except Exception as e: self.on_error(str(e))

    def find_games(self):
        root=QFileDialog.getExistingDirectory(self,"Choose a drive or parent folder to search (e.g. D:/)")
        if not root: return
        self.status.setText("Searching for installed games. Large drives may take a little time…")
        self.run_task(discover_games,[root],callback=self.show_discovered_games)

    def show_discovered_games(self,games):
        if not games:
            self.status.setText("No likely game installations found in the selected location.")
            QMessageBox.information(self,"Game discovery","No likely game installations were found. You can still choose any game folder manually.")
            return
        labels=[f"{g['name']}  |  {g['engine']}  |  {g['path']}" for g in games]
        choice,ok=QInputDialog.getItem(self,"Discovered games",f"Found {len(games)} likely installations. Select one:",labels,0,False)
        if not ok: return
        item=games[labels.index(choice)]
        try:
            self.set_game(item["path"],item)
            self.status.setText(f"Found via {item.get('discovery_source','scan')}")
        except Exception as e: self.on_error(str(e))

    def run_task(self,fn,*args,callback=None):
        if self.task and self.task.isRunning():
            QMessageBox.information(self,"Please wait","Another scan or translation task is already running."); return
        self.progress.setValue(10)
        self.task=Task(fn,*args); self.task.done.connect(callback or self.on_error)
        self.task.failed.connect(self.on_error); self.task.start()

    def set_unreal_tool(self):
        path,_=QFileDialog.getOpenFileName(self,"Select UEExtractor.exe","","UEExtractor (UEExtractor.exe)")
        if not path: return
        if Path(path).name.lower()!="ueextractor.exe":
            QMessageBox.warning(self,"Invalid tool","Select the official UEExtractor.exe file.")
            return
        self.unreal_extractor_path=path
        self.unreal_tool_label.setText(f"Configured: {Path(path).parent}")
        self.status.setText("UEExtractor configured. The tool is optional and is not bundled with GameLingo.")

    def _ensure_unreal_tool(self):
        if self.unreal_extractor_path and Path(self.unreal_extractor_path).is_file():
            return self.unreal_extractor_path
        self.set_unreal_tool()
        return self.unreal_extractor_path

    def extract_unreal_archives(self):
        if not self.game_path:
            QMessageBox.information(self,"Game folder","Choose or discover an Unreal game folder first."); return
        if self.game_info.get("engine")!="Unreal Engine":
            QMessageBox.information(self,"Unreal game required","Select a game detected as Unreal Engine before using this adapter."); return
        tool=self._ensure_unreal_tool()
        if not tool: return
        output=QFileDialog.getExistingDirectory(self,"Choose an export folder outside the game installation")
        if not output: return
        path_filter,ok=QInputDialog.getText(self,"Optional localization path filter",
            "Virtual archive path filter (leave empty to scan all supported localization data):")
        if not ok: return
        self.status.setText("UEExtractor is scanning Unreal PAK/IoStore localization. Original game archives will not be changed…")
        self.run_task(extract_unreal_localization,self.game_path,tool,output,path_filter,
                      callback=self.show_unreal_records)

    def show_unreal_records(self,result):
        records=result.get("records",[])
        self.unreal_csv_files=result.get("csv_files",[])
        self.show_records(records)
        self.status.setText(
            f"Extracted {len(records)} Unreal localization entries from {len(self.unreal_csv_files)} CSV file(s). "
            f"Export: {result.get('output_dir','')}. Translate, review, then build LOCRES output."
        )

    def build_unreal_translations(self):
        if not self.records or not self.translations or not any(r.get("source_format")=="unreal_locres_csv" for r in self.records):
            QMessageBox.information(self,"No Unreal translations","Extract Unreal localization, translate the entries, and review the Arabic column first."); return
        tool=self._ensure_unreal_tool()
        if not tool: return
        output=QFileDialog.getExistingDirectory(self,"Choose an empty LOCRES output folder outside the game installation")
        if not output: return
        translated=sum(1 for i,r in enumerate(self.records)
                       if r.get("source_format")=="unreal_locres_csv" and self.translations.get(i,"").strip())
        answer=QMessageBox.question(self,"Build Unreal LOCRES",
            f"Build LOCRES output for up to {translated} translated entries?\n\n"
            "This creates translated CSV and .locres files in the selected output folder. "
            "It does not overwrite PAK/IoStore archives or install files into the game. Continue?",
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes: return
        self.status.setText("Building translated Unreal LOCRES files…")
        self.run_task(build_unreal_locres,tool,self.records,self.translations,output,
                      callback=self.show_unreal_outputs)

    def show_unreal_outputs(self,outputs):
        self.progress.setValue(100)
        lines=[]
        for item in outputs:
            lines.append(f"{Path(item['locres']).name}  ·  {item['size']:,} bytes")
        self.status.setText(f"Built {len(outputs)} Unreal LOCRES file(s). They are export artifacts, not installed into the game.")
        QMessageBox.information(self,"Unreal LOCRES generated",
            "Generated files:\n\n"+"\n".join(lines)+"\n\n"
            "Next: place each file in the matching target-language Localization folder only after verifying the game's culture path and engine compatibility. Keep the original files backed up.")

    def set_gdre_tool(self):
        path,_=QFileDialog.getOpenFileName(self,"Select GDRE_Tools.exe","","Godot RE Tools (GDRE_Tools.exe)")
        if not path: return
        if Path(path).suffix.lower()!=".exe" or "gdre" not in Path(path).stem.lower():
            QMessageBox.warning(self,"Invalid tool","Select GDRE_Tools.exe from the official Godot RE Tools release.")
            return
        self.gdre_tool_path=path
        self.gdre_tool_label.setText(f"Configured: {Path(path).parent}")
        self.status.setText("Godot RE Tools configured. PCK extraction is read-only in this build.")

    def _ensure_gdre_tool(self):
        if self.gdre_tool_path and Path(self.gdre_tool_path).is_file():
            return self.gdre_tool_path
        self.set_gdre_tool()
        return self.gdre_tool_path

    def extract_godot_archive(self):
        if not self.game_path:
            QMessageBox.information(self,"Game folder","Choose or discover a Godot game folder first."); return
        if self.game_info.get("engine")!="Godot":
            QMessageBox.information(self,"Godot game required","Select a game detected as Godot before using this adapter."); return
        tool=self._ensure_gdre_tool()
        if not tool: return
        pck,_=QFileDialog.getOpenFileName(self,"Select a Godot PCK archive",str(self.game_path),"Godot PCK (*.pck)")
        if not pck: return
        output=QFileDialog.getExistingDirectory(self,"Choose an empty extraction folder outside the game installation")
        if not output: return
        self.status.setText("Godot RE Tools is extracting the PCK. The original archive will not be changed…")
        self.run_task(extract_godot_pck,self.game_path,pck,tool,output,
                      callback=self.show_godot_records)

    def show_godot_records(self,result):
        records=result.get("records",[])
        self.show_records(records)
        self.status.setText(
            f"Extracted {len(records)} readable Godot strings from {Path(result['pck_path']).name}. "
            f"Output: {result.get('output_dir','')}. Translation is available; PCK repacking is not enabled yet."
        )

    def scan(self):
        if not self.game_path:
            QMessageBox.information(self,"Game folder","Choose or discover a game folder first."); return
        self.run_task(extract_folder,self.game_path,callback=self.show_records)

    def show_records(self,records):
        self.records=records; self.translations={}; self.table.setRowCount(len(records))
        for i,r in enumerate(records):
            self.table.setItem(i,0,QTableWidgetItem(f"{r['file']} · {r['key']}"))
            self.table.setItem(i,1,QTableWidgetItem(r["text"]))
            self.table.setItem(i,2,QTableWidgetItem(""))
        self.progress.setValue(100)
        self.status.setText(f"Found {len(records)} readable strings. Packed archives are reported separately.")


    def scan_unity_assets(self):
        if not self.game_path:
            QMessageBox.information(self,"Game folder","Choose or discover a game folder first."); return
        if self.game_info.get("engine") != "Unity":
            QMessageBox.information(self,"Unity game required","This extractor is for Unity games. Use Scan dialogue for readable loose files."); return
        self.status.setText("Reading Unity asset bundles. Original game files will not be modified…")
        self.run_task(extract_unity_text_assets,self.game_path,callback=self.show_unity_records)

    def show_unity_records(self,records):
        self.show_records(records)
        self.status.setText(
            f"Extracted {len(records)} readable Unity TextAsset strings. "
            "Bundle contents are catalog-only; direct bundle patching is not enabled."
        )

    def translate(self):
        if not self.records:
            QMessageBox.information(self,"No strings","Scan the game folder first."); return
        if not self.key.text().strip():
            QMessageBox.warning(self,"API key required","Create a Gemini API key and paste it above."); return
        source=self.source_language.currentText()
        target=self.target_language.currentText()
        if source == target:
            QMessageBox.warning(self,"Translation direction","Choose two different languages."); return
        self.table.setHorizontalHeaderLabels(["File / key",source,target])
        texts=[r["text"] for r in self.records]
        self.run_task(translate_batch,texts,self.key.text().strip(),self.model.text().strip(),
                      self.game_info,90,source,target,callback=self.show_translations)

    def show_translations(self,values):
        if len(values)!=len(self.records):
            self.on_error("Translation count does not match source entries."); return
        self.translations={i:v for i,v in enumerate(values)}
        for i,v in enumerate(values): self.table.setItem(i,2,QTableWidgetItem(v))
        self.progress.setValue(100); self.status.setText("File translation completed. Review before installing.")

    def install_json(self):
        if not self.game_path or not self.records or not self.translations:
            QMessageBox.information(self,"No translations","Select a game, scan its text files, and translate them first."); return
        supported=sum(1 for i,r in enumerate(self.records) if r["file"].lower().endswith(".json") and self.translations.get(i,""))
        if not supported:
            QMessageBox.information(self,"No supported JSON entries","This build can directly patch loose JSON files only. Use the catalog/overlay for other formats."); return
        answer=QMessageBox.question(
            self,"Create reversible game patch",
            f"GameLingo can patch up to {supported} translated JSON entries. It will create a timestamped backup first. Continue?",
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes: return
        try:
            manifest=create_json_patch(self.game_path,self.records,self.translations)
            self.progress.setValue(100)
            self.status.setText(f"Installed {sum(len(x['entries']) for x in manifest['changes'])} JSON translations. Backup created.")
            QMessageBox.information(self,"Patch installed",f"Supported JSON translations were installed.\n\nBackup manifest:\n{manifest['manifest_path']}\n\nRestore the originals using the manifest if needed.")
        except Exception as e: self.on_error(str(e))


    def install_subtitles(self):
        if not self.game_path or not self.records or not self.translations:
            QMessageBox.information(self,"No translations","Select a game, scan its files, and translate them first."); return
        supported=sum(
            1 for i,r in enumerate(self.records)
            if Path(r.get("file","")).suffix.lower() in {".srt",".vtt"}
            and str(r.get("key","")).startswith("subtitle:")
            and self.translations.get(i,"")
        )
        if not supported:
            QMessageBox.information(self,"No supported subtitles","No translated SRT/VTT subtitle cues were found."); return
        answer=QMessageBox.question(
            self,"Install subtitle translation",
            f"GameLingo can install up to {supported} plain-text subtitle cues. "
            "It will preserve cue timing, create backups, and skip markup or changed source cues. Continue?",
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes: return
        try:
            manifest=create_subtitle_patch(self.game_path,self.records,self.translations)
            count=sum(len(x["entries"]) for x in manifest["changes"])
            self.status.setText(f"Installed {count} SRT/VTT subtitle cues. Original files backed up.")
            QMessageBox.information(self,"Subtitles installed",f"Installed {count} subtitle cue(s).\n\nBackup manifest:\n{manifest['manifest_path']}")
        except Exception as e:
            self.on_error(str(e))

    def restore_game_backup(self):
        manifest,_=QFileDialog.getOpenFileName(self,"Select GameLingo backup manifest","","GameLingo manifest (manifest.json)")
        if not manifest: return
        answer=QMessageBox.question(self,"Restore original files","This will restore the exact backed-up JSON and subtitle files. Continue?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes: return
        try:
            restored=restore_patch(manifest)
            self.status.setText(f"Restored {len(restored)} original game files.")
            QMessageBox.information(self,"Restore complete",f"Restored {len(restored)} file(s) from backup.")
        except Exception as e:
            self.on_error(str(e))

    def start_overlay(self):
        if self.ocr_worker and self.ocr_worker.isRunning():
            return
        if not self.key.text().strip():
            QMessageBox.warning(self,"API key required","Enter your Gemini API key before starting live translation."); return
        self.overlay=SubtitleOverlay(self.target_language.currentText())
        self.overlay.show()
        self.ocr_worker=OCRTranslationWorker(self.key.text().strip(),self.model.text().strip(),self.game_info,\n                                            source_language=self.source_language.currentText(),\n                                            target_language=self.target_language.currentText())
        self.ocr_worker.translated.connect(self.overlay.set_translation)
        self.ocr_worker.status.connect(self.status.setText)
        self.ocr_worker.failed.connect(self.on_error)
        self.ocr_worker.finished.connect(self.overlay_stopped)
        self.ocr_worker.start()
        self.start_live.setEnabled(False); self.stop_live.setEnabled(True)

    def stop_overlay(self):
        if self.ocr_worker and self.ocr_worker.isRunning():
            self.ocr_worker.stop()
            self.stop_live.setEnabled(False)
            self.status.setText("Stopping after the current translation request…")
            return
        self.overlay_stopped()

    def overlay_stopped(self):
        self.start_live.setEnabled(True); self.stop_live.setEnabled(False)
        if self.overlay:
            self.overlay.close(); self.overlay=None

    def export(self):
        if not self.records:
            QMessageBox.information(self,"No data","Scan and translate a game first."); return
        folder=QFileDialog.getExistingDirectory(self,"Choose output folder")
        if not folder: return
        try:
            dest=export_catalog(self.records,self.translations,Path(folder),self.game_info)
            QMessageBox.information(self,"Export complete",f"Catalog saved to:\n{dest}")
        except Exception as e: self.on_error(str(e))

    def on_error(self,message):
        self.progress.setValue(0); self.status.setText("An error occurred.")
        QMessageBox.critical(self,"GameLingo",message)

    def closeEvent(self,event):
        if self.ocr_worker and self.ocr_worker.isRunning():
            self.ocr_worker.stop(); self.ocr_worker.wait(40000)
        event.accept()

def main():
    app=QApplication(sys.argv); app.setStyleSheet(STYLE)
    w=Window(); w.show(); sys.exit(app.exec())

if __name__=="__main__": main()
