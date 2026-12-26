from __future__ import annotations

import sys
import threading
import time

import numpy as np
import sounddevice as sd
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QMainWindow, QPushButton, QSpinBox, QComboBox, QVBoxLayout, QWidget

from smartmic.core.silence_detector import SilenceDetector
from smartmic.integrations.discord_controller import DiscordController


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SmartMic")
        self.setFixedSize(390, 470)
        self.settings = QSettings("SmartMic", "SmartMic")
        self.controller = DiscordController()
        self.stream = None
        self.detector = None
        self.rms = 0.0
        self.muted_by_smartmic = False
        self.lock = threading.Lock()
        self.hotkey_handle = None
        self._build_ui(); self._load_settings()
        self.refresh = QTimer(self); self.refresh.timeout.connect(self._refresh); self.refresh.start(250)

    def _build_ui(self) -> None:
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#17191f; color:#e9eaed; font-size:14px; }
            QGroupBox { border:1px solid #30343d; border-radius:10px; margin-top:12px; padding:14px 10px 10px; }
            QGroupBox::title { subcontrol-origin:margin; left:12px; padding:0 5px; color:#aeb4c0; }
            QPushButton { background:#5865f2; border:0; border-radius:7px; padding:9px; font-weight:600; }
            QSpinBox, QDoubleSpinBox, QComboBox { background:#242832; border:1px solid #3a404c; border-radius:6px; padding:6px; }
        """)
        root = QWidget(); layout = QVBoxLayout(root); layout.setContentsMargins(20, 18, 20, 18)
        title = QLabel("SmartMic"); title.setStyleSheet("font-size:25px; font-weight:700;")
        subtitle = QLabel("Discord silence assistant"); subtitle.setStyleSheet("color:#9ba1ad;")
        layout.addWidget(title); layout.addWidget(subtitle)
        status_box = QGroupBox("Status"); status_layout = QVBoxLayout(status_box)
        self.discord_status = QLabel("Discord: checking…"); self.discord_status.setStyleSheet("font-size:16px; font-weight:600;")
        self.level = QLabel("Microphone level: 0.000"); self.level.setStyleSheet("color:#9ba1ad;")
        self.timer_label = QLabel("Timer: idle")
        status_layout.addWidget(self.discord_status); status_layout.addWidget(self.level); status_layout.addWidget(self.timer_label); layout.addWidget(status_box)
        settings_box = QGroupBox("Monitoring"); form = QFormLayout(settings_box)
        self.timeout = QSpinBox(); self.timeout.setRange(1, 120); self.timeout.setSuffix(" min")
        self.threshold = QDoubleSpinBox(); self.threshold.setRange(0.001, 0.5); self.threshold.setDecimals(3); self.threshold.setSingleStep(0.005)
        self.hotkey = QComboBox(); self.hotkey.addItems(["ctrl+alt+m", "ctrl+shift+u", "ctrl+alt+u"])
        form.addRow("Silence timeout", self.timeout); form.addRow("Voice threshold", self.threshold); form.addRow("Manual unmute", self.hotkey); layout.addWidget(settings_box)
        controls = QHBoxLayout(); self.start_button = QPushButton("Start monitoring"); self.start_button.clicked.connect(self.toggle_monitoring); self.auto_mute = QCheckBox("Automatic Discord mute"); self.auto_mute.setChecked(True)
        controls.addWidget(self.start_button); controls.addWidget(self.auto_mute); layout.addLayout(controls)
        note = QLabel("Discord state is best-effort; SmartMic never changes the Windows microphone."); note.setWordWrap(True); note.setStyleSheet("color:#888f9c; font-size:11px;"); layout.addWidget(note); layout.addStretch(); self.setCentralWidget(root)

    def _load_settings(self) -> None:
        self.timeout.setValue(int(self.settings.value("timeout", 5))); self.threshold.setValue(float(self.settings.value("threshold", 0.02))); self.hotkey.setCurrentText(str(self.settings.value("hotkey", "ctrl+alt+m")))

    def _save_settings(self) -> None:
        self.settings.setValue("timeout", self.timeout.value()); self.settings.setValue("threshold", self.threshold.value()); self.settings.setValue("hotkey", self.hotkey.currentText())

    def toggle_monitoring(self) -> None:
        self._stop() if self.stream is not None else self._start()

    def _start(self) -> None:
        self._save_settings(); self.detector = SilenceDetector(self.timeout.value() * 60, self.threshold.value())
        try:
            import keyboard
            self.hotkey_handle = keyboard.add_hotkey(self.hotkey.currentText(), self._manual_unmute)
            self.stream = sd.InputStream(channels=1, blocksize=1024, callback=self._audio_callback); self.stream.start()
        except Exception as exc:
            self._stop(); self.discord_status.setText(f"Microphone error: {exc}"); return
        self.start_button.setText("Stop monitoring"); self.discord_status.setText("Discord: ready (state unverified)")

    def _stop(self) -> None:
        try:
            import keyboard
            if self.hotkey_handle is not None: keyboard.remove_hotkey(self.hotkey_handle)
        except Exception: pass
        self.hotkey_handle = None
        if self.stream is not None: self.stream.stop(); self.stream.close(); self.stream = None
        self.start_button.setText("Start monitoring"); self.timer_label.setText("Timer: idle")

    def _audio_callback(self, indata, frames, callback_time, status) -> None:
        self.rms = float(np.sqrt(np.mean(np.square(indata[:, 0], dtype=np.float64))))
        if self.detector is not None and self.detector.process_rms(self.rms) and self.auto_mute.isChecked() and not self.muted_by_smartmic:
            with self.lock:
                if not self.muted_by_smartmic: self.controller.send_mute_hotkey(); self.muted_by_smartmic = True; self.detector.reset()

    def _manual_unmute(self) -> None:
        if self.detector is None: return
        with self.lock:
            if self.muted_by_smartmic: self.controller.send_mute_hotkey(); self.muted_by_smartmic = False
            self.detector.reset()

    def _refresh(self) -> None:
        self.level.setText(f"Microphone level: {self.rms:.3f}")
        if self.muted_by_smartmic: self.discord_status.setText("Discord: mute shortcut sent (unverified)")
        elif self.stream is not None and self.detector is not None:
            elapsed = time.monotonic() - (self.detector.last_voice_at or time.monotonic()); self.timer_label.setText(f"Timer: {max(0, self.detector.timeout_seconds - elapsed):.0f}s remaining")
        else: self.timer_label.setText("Timer: idle")

    def closeEvent(self, event: QCloseEvent) -> None:
        self._stop(); self._save_settings(); event.accept()


def run() -> int:
    app = QApplication(sys.argv); window = MainWindow(); window.show(); return app.exec()


if __name__ == "__main__": raise SystemExit(run())
