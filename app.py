import sys
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,
 QLabel,QPushButton,QFileDialog,QLineEdit,QTableWidget,QTableWidgetItem,QHeaderView,
 QMessageBox,QProgressBar,QFrame,QFormLayout)
from gamelingo.scanner import inspect_game
from gamelingo.extractors import extract_folder
from gamelingo.translator import translate_batch
from gamelingo.exporter import export_catalog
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
        self.setWindowTitle("GameLingo 0.1.0")
        self.resize(1120,760); self.setMinimumSize(900,620)
        self.game_path=None; self.game_info={}; self.records=[]; self.translations={}
        self.task=None; self.ocr_worker=None; self.overlay=None
        root=QWidget(); self.setCentralWidget(root)
        layout=QVBoxLayout(root); layout.setContentsMargins(26,22,26,22); layout.setSpacing(14)
        brand=QLabel("◈  GameLingo  ·  0.1.0"); brand.setObjectName("brand"); layout.addWidget(brand)
        subtitle=QLabel("GAME LOCALIZATION STUDIO  ·  WINDOWS 10 / 11")
        subtitle.setObjectName("muted"); layout.addWidget(subtitle)
        panel=QFrame(); panel.setObjectName("panel"); p=QVBoxLayout(panel); p.setContentsMargins(18,16,18,16)
        self.game_label=QLabel("No game folder selected"); self.game_label.setStyleSheet("font-size:13pt;font-weight:700")
        p.addWidget(self.game_label)
        self.engine_label=QLabel("Choose a game folder to inspect supported text files.")
        self.engine_label.setObjectName("muted"); p.addWidget(self.engine_label)
        row=QHBoxLayout()
        for label,fn in [("Choose game folder",self.choose_folder),("Scan dialogue",self.scan),("Translate files",self.translate),("Export catalog",self.export)]:
            b=QPushButton(label); b.clicked.connect(fn); row.addWidget(b)
        p.addLayout(row); layout.addWidget(panel)
        settings=QFrame(); settings.setObjectName("panel"); sf=QFormLayout(settings)
        self.key=QLineEdit(); self.key.setEchoMode(QLineEdit.Password); self.key.setPlaceholderText("Gemini API key — used only on this device")
        self.model=QLineEdit("gemini-2.5-flash")
        sf.addRow("Gemini API key",self.key); sf.addRow("Model",self.model)
        live_row=QHBoxLayout()
        self.start_live=QPushButton("Start live subtitle translation")
        self.stop_live=QPushButton("Stop overlay"); self.stop_live.setEnabled(False)
        self.start_live.clicked.connect(self.start_overlay); self.stop_live.clicked.connect(self.stop_overlay)
        live_row.addWidget(self.start_live); live_row.addWidget(self.stop_live)
        sf.addRow("In-game overlay",live_row)
        self.status=QLabel("Ready"); self.status.setObjectName("muted"); sf.addRow("Status",self.status)
        layout.addWidget(settings)
        self.table=QTableWidget(0,3); self.table.setHorizontalHeaderLabels(["File / key","Original","Arabic"])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        layout.addWidget(self.table,1)
        self.progress=QProgressBar(); self.progress.setRange(0,100); self.progress.setValue(0); layout.addWidget(self.progress)
        note=QLabel("Safe mode: catalog export does not modify game files. Live OCR reads the lower 48% of the primary display.")
        note.setObjectName("muted"); layout.addWidget(note)

    def choose_folder(self):
        path=QFileDialog.getExistingDirectory(self,"Select game folder")
        if not path: return
        self.game_path=Path(path); self.game_info=inspect_game(self.game_path)
        self.game_label.setText(self.game_path.name)
        self.engine_label.setText(f"Engine: {self.game_info['engine']}  ·  Text candidates: {self.game_info['text_files']}  ·  Archives detected: {self.game_info['archives']}")

    def run_task(self,fn,*args,callback=None):
        self.progress.setValue(10)
        self.task=Task(fn,*args); self.task.done.connect(callback or self.on_error)
        self.task.failed.connect(self.on_error); self.task.start()

    def scan(self):
        if not self.game_path:
            QMessageBox.information(self,"Game folder","Choose a game folder first."); return
        self.run_task(extract_folder,self.game_path,callback=self.show_records)

    def show_records(self,records):
        self.records=records; self.translations={}; self.table.setRowCount(len(records))
        for i,r in enumerate(records):
            self.table.setItem(i,0,QTableWidgetItem(f"{r['file']} · {r['key']}"))
            self.table.setItem(i,1,QTableWidgetItem(r["text"]))
            self.table.setItem(i,2,QTableWidgetItem(""))
        self.progress.setValue(100)
        self.status.setText(f"Found {len(records)} translatable strings.")

    def translate(self):
        if not self.records:
            QMessageBox.information(self,"No strings","Scan the game folder first."); return
        if not self.key.text().strip():
            QMessageBox.warning(self,"API key required","Create a Gemini API key and paste it above."); return
        texts=[r["text"] for r in self.records]
        self.run_task(translate_batch,texts,self.key.text().strip(),self.model.text().strip(),self.game_info,callback=self.show_translations)

    def show_translations(self,values):
        if len(values)!=len(self.records):
            self.on_error("Translation count does not match source entries."); return
        self.translations={i:v for i,v in enumerate(values)}
        for i,v in enumerate(values): self.table.setItem(i,2,QTableWidgetItem(v))
        self.progress.setValue(100); self.status.setText("File translation completed.")

    def start_overlay(self):
        if self.ocr_worker and self.ocr_worker.isRunning():
            return
        if not self.key.text().strip():
            QMessageBox.warning(self,"API key required","Enter your Gemini API key before starting live translation."); return
        self.overlay=SubtitleOverlay()
        self.overlay.show()
        self.ocr_worker=OCRTranslationWorker(
            self.key.text().strip(), self.model.text().strip(), self.game_info
        )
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
