"""Live subtitle OCR and translation overlay.

The worker captures only the lower portion of the primary display, stabilizes OCR
text across consecutive frames, and translates each new subtitle once.
"""
import time
import re
import numpy as np
import mss
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
from gamelingo.translator import translate_batch


class OCRTranslationWorker(QThread):
    translated = Signal(str)
    status = Signal(str)
    failed = Signal(str)

    def __init__(self, api_key, model, game_context=None, interval=1.0, source_language="English", target_language="Arabic"):
        super().__init__()
        self.api_key = api_key
        self.model = model or "gemini-2.5-flash"
        self.game_context = game_context or {}
        self.source_language = source_language
        self.target_language = target_language
        self.interval = max(0.7, float(interval))
        self._running = True

    def stop(self):
        self._running = False

    def _read_lines(self, result):
        lines = []
        if not result:
            return lines
        # RapidOCR returns (results, elapsed); each result is [box, text, score].
        rows = result[0] if isinstance(result, tuple) else result
        for row in rows or []:
            try:
                text = str(row[1]).strip()
                score = float(row[2])
                if text and score >= 0.45 and (self.source_language.casefold() != "english" or not re.search(r"[\u0600-\u06FF]", text)):
                    lines.append(text)
            except (IndexError, TypeError, ValueError):
                continue
        return lines

    def run(self):
        try:
            from rapidocr_onnxruntime import RapidOCR
            self.status.emit("Loading OCR engine…")
            ocr = RapidOCR()
            previous = ""
            candidate = ""
            stable_count = 0
            last_translation = ""
            last_call = 0.0
            self.status.emit("Live OCR is running. Show subtitles near the bottom of the screen.")
            with mss.mss() as capture:
                monitor = capture.monitors[1]
                while self._running:
                    width = monitor["width"]
                    height = monitor["height"]
                    # Most games place dialogue/subtitles in the lower screen area.
                    region = {
                        "left": monitor["left"],
                        "top": monitor["top"] + int(height * 0.52),
                        "width": width,
                        "height": max(1, int(height * 0.48)),
                    }
                    shot = np.asarray(capture.grab(region))[:, :, :3]
                    result, _ = ocr(shot)
                    lines = self._read_lines(result)
                    current = " ".join(lines).strip()
                    current = " ".join(current.split())
                    if current and current == candidate:
                        stable_count += 1
                    elif current:
                        candidate = current
                        stable_count = 1
                    else:
                        candidate = ""
                        stable_count = 0

                    now = time.monotonic()
                    if (stable_count >= 2 and candidate != previous
                            and candidate != last_translation and now - last_call >= 1.0):
                        previous = candidate
                        last_call = now
                        self.status.emit("Translating detected subtitle…")
                        translated = translate_batch(
                            [candidate], self.api_key, self.model, self.game_context, timeout=25,
                            source_language=self.source_language, target_language=self.target_language
                        )[0]
                        if translated and self._running:
                            last_translation = candidate
                            self.translated.emit(translated)
                        self.status.emit("Live OCR is running.")
                    # A short sleep keeps CPU usage manageable.
                    for _ in range(int(self.interval * 10)):
                        if not self._running:
                            break
                        time.sleep(0.1)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.status.emit("Live OCR stopped.")


class SubtitleOverlay(QWidget):
    def __init__(self, target_language="Arabic"):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
        self.label = QLabel("")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setLayoutDirection(Qt.LayoutDirection.RightToLeft if str(target_language).casefold() == "arabic" else Qt.LayoutDirection.LeftToRight)
        self.label.setStyleSheet(
            "QLabel { color:#ffffff; background:rgba(9,13,25,220); "
            "border:1px solid rgba(151,125,255,210); border-radius:12px; "
            "padding:12px 22px; font-family:'Segoe UI'; font-size:17pt; "
            "font-weight:600; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label)
        screen = self.screen() or __import__("PySide6.QtWidgets", fromlist=["QApplication"]).QApplication.primaryScreen()
        geometry = screen.availableGeometry()
        self.setGeometry(geometry.left() + int(geometry.width() * 0.12),
                         geometry.top() + int(geometry.height() * 0.79),
                         int(geometry.width() * 0.76), 92)

    def set_translation(self, text):
        self.label.setText(text)
        self.adjustSize()
        screen = self.screen()
        if screen:
            geometry = screen.availableGeometry()
            self.setGeometry(geometry.left() + int(geometry.width() * 0.10),
                             geometry.top() + int(geometry.height() * 0.78),
                             int(geometry.width() * 0.80), max(78, self.sizeHint().height()))
