import sys
import os
import time
import socket
import uuid
import json
import threading
import webbrowser
import urllib.request
import urllib.error
from datetime import datetime

if sys.platform == "win32":
    import winsound

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QListWidget, QFileDialog, QProgressBar,
    QMessageBox, QFrame, QListWidgetItem, QScrollArea,
    QSizePolicy, QDialog, QLineEdit, QCheckBox, QMenu,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread, pyqtSlot, QSize, QTimer
from PyQt6.QtGui import QIcon, QFont, QColor, QDragEnterEvent, QDropEvent, QPixmap, QPainter
from network_manager import NetworkManager, get_unique_path

APP_VERSION = "v2.0.1"
DEFAULT_GITHUB_REPO = "XEYBEIR/dosya_sistemi"
UPDATE_SNOOZE_SECONDS = 3 * 24 * 60 * 60  # 3 gün
APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP_ICON_PATH = os.path.join(APP_DIR, "icon.png")

if sys.platform == "win32":
    APP_DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "AgDosyaSistemi")
else:
    APP_DATA_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "AgDosyaSistemi")

if not os.path.exists(APP_DATA_DIR):
    os.makedirs(APP_DATA_DIR, exist_ok=True)
HISTORY_FILE = os.path.join(APP_DATA_DIR, "transfer_history.json")
CONFIG_FILE = os.path.join(APP_DATA_DIR, "config.json")


def parse_version(ver_str):
    cleaned = str(ver_str).strip().lstrip("vV")
    parts = []
    for p in cleaned.split("."):
        num = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(num) if num else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def check_github_update(repo):
    """GitHub Releases API üzerinden en son sürümü kontrol eder."""
    repo = (repo or DEFAULT_GITHUB_REPO).strip().strip("/")
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AgDosyaSistemi-Updater", "Accept": "application/vnd.github+json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        latest_tag = data.get("tag_name") or data.get("name") or APP_VERSION
        release_url = data.get("html_url") or f"https://github.com/{repo}/releases"
        has_update = parse_version(latest_tag) > parse_version(APP_VERSION)
        return {
            "has_update": has_update,
            "latest_version": latest_tag if latest_tag.startswith(("v", "V")) else f"v{latest_tag}",
            "url": release_url,
            "error": None
        }
    except urllib.error.HTTPError as e:
        if e.code == 404:
            try:
                repo_req = urllib.request.Request(
                    f"https://api.github.com/repos/{repo}",
                    headers={"User-Agent": "AgDosyaSistemi-Updater", "Accept": "application/vnd.github+json"}
                )
                with urllib.request.urlopen(repo_req, timeout=6):
                    return {
                        "has_update": False,
                        "latest_version": APP_VERSION,
                        "url": "",
                        "error": None,
                        "note": "Henüz yayınlanmış bir sürüm (Release) yok."
                    }
            except Exception:
                pass
            return {"has_update": False, "latest_version": APP_VERSION, "url": "", "error": "Repo veya sürüm bulunamadı (404)"}
        return {"has_update": False, "latest_version": APP_VERSION, "url": "", "error": f"HTTP {e.code}"}
    except Exception as e:
        return {"has_update": False, "latest_version": APP_VERSION, "url": "", "error": str(e)}


class UpdateCheckerThread(QThread):
    result_ready = pyqtSignal(dict)

    def __init__(self, repo):
        super().__init__()
        self.repo = repo

    def run(self):
        self.result_ready.emit(check_github_update(self.repo))


def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_history(history):
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history[-150:], f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def load_config():
    default_config = {
        "device_id": str(uuid.uuid4())[:8],
        "device_name": socket.gethostname(),
        "download_path": os.path.join(os.path.expanduser("~"), "Downloads", "AG_DOSYA_SISTEMI"),
        "trusted_devices": {},  # {device_id: device_name}
        "github_repo": DEFAULT_GITHUB_REPO,
        "update_snooze_until": 0
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                default_config.update(cfg)
                if default_config.get("github_repo") == "besir/AgDosyaSistemi":
                    default_config["github_repo"] = DEFAULT_GITHUB_REPO
        except Exception:
            pass
    else:
        save_config(default_config)
    return default_config


def save_config(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


class HistoryDialog(QDialog):
    def __init__(self, history, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Transfer Geçmişi")
        self.setMinimumSize(740, 440)
        self.setStyleSheet("""
            QDialog { background-color: #ffffff; }
            QLabel#HistoryTitle {
                color: #1e272e; font-size: 15px; font-weight: bold;
            }
            QLabel#HistorySubtitle {
                color: #636e72; font-size: 12px;
            }
            QTableWidget {
                background-color: #ffffff;
                border: 1px solid #dfe6e9;
                border-radius: 8px;
                gridline-color: transparent;
                color: #2d3436;
                font-size: 13px;
                outline: 0;
            }
            QTableWidget::item {
                padding: 8px 10px;
                border-bottom: 1px solid #f1f2f6;
            }
            QTableWidget::item:selected {
                background-color: #eef6fd;
                color: #1e272e;
            }
            QHeaderView::section {
                background-color: #f8f9fa;
                color: #636e72;
                font-weight: bold;
                font-size: 12px;
                padding: 8px 10px;
                border: none;
                border-bottom: 1px solid #dfe6e9;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 10px;
                margin: 4px 2px 4px 0px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background: #cbd5e1;
                min-height: 28px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover { background: #94a3b8; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
                background: none;
                border: none;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent;
                border: none;
            }
            QPushButton {
                background-color: #0984e3; color: white; border-radius: 8px;
                padding: 9px 22px; font-weight: bold; border: none;
            }
            QPushButton:hover { background-color: #0773c5; }
            QPushButton#ClearBtn {
                background-color: #ff7675; color: white;
            }
            QPushButton#ClearBtn:hover { background-color: #e66767; }
            QPushButton#ClearBtn:disabled {
                background-color: #dfe6e9; color: #95a5a6;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        header_layout = QHBoxLayout()
        title_lbl = QLabel("Son 150 Transfer")
        title_lbl.setObjectName("HistoryTitle")
        header_layout.addWidget(title_lbl)
        header_layout.addStretch()
        entries = list(reversed(history[-150:]))
        self.count_lbl = QLabel(f"{len(entries)} kayıt")
        self.count_lbl.setObjectName("HistorySubtitle")
        header_layout.addWidget(self.count_lbl)
        layout.addLayout(header_layout)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Dosya Adı", "Yön", "Cihaz", "Boyut", "Durum", "Tarih"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 74)
        self.table.setColumnWidth(2, 130)
        self.table.setColumnWidth(3, 82)
        self.table.setColumnWidth(4, 102)
        self.table.setColumnWidth(5, 128)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        status_map = {
            "completed": ("Tamamlandı", "#00875a"),
            "cancelled": ("İptal Edildi", "#d97706"),
            "rejected": ("Reddedildi", "#d63031"),
            "error": ("Hata", "#d63031"),
            "skipped": ("Atlandı", "#636e72"),
        }

        self.table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            self.table.setRowHeight(row, 40)
            name = entry.get("file_name", "")
            direction = "Giden" if entry.get("is_sender") else "Gelen"
            target = entry.get("target_name", "")
            size_text = self._format_size(entry.get("size", 0))
            status_key = entry.get("status", "")
            status_text, status_color = status_map.get(status_key, (status_key or "-", "#636e72"))
            time_str = entry.get("time", "")

            name_item = QTableWidgetItem(name)
            name_item.setToolTip(name)
            self.table.setItem(row, 0, name_item)

            dir_item = QTableWidgetItem(direction)
            dir_item.setForeground(QColor("#0984e3" if entry.get("is_sender") else "#00875a"))
            self.table.setItem(row, 1, dir_item)

            target_item = QTableWidgetItem(target)
            target_item.setToolTip(target)
            self.table.setItem(row, 2, target_item)

            size_item = QTableWidgetItem(size_text)
            size_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 3, size_item)

            status_item = QTableWidgetItem(status_text)
            status_item.setForeground(QColor(status_color))
            status_font = QFont()
            status_font.setBold(True)
            status_item.setFont(status_font)
            self.table.setItem(row, 4, status_item)

            time_item = QTableWidgetItem(time_str)
            time_item.setForeground(QColor("#636e72"))
            self.table.setItem(row, 5, time_item)

        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        self.clear_btn = QPushButton("Geçmişi Temizle")
        self.clear_btn.setObjectName("ClearBtn")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.setEnabled(bool(entries))
        self.clear_btn.clicked.connect(self.clear_history)
        btn_layout.addWidget(self.clear_btn)
        btn_layout.addStretch()
        close_btn = QPushButton("Kapat")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

        self.history_cleared = False

    @staticmethod
    def _format_size(size_bytes):
        if size_bytes < 1024:
            return f"{size_bytes} B"
        if size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        if size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"

    def clear_history(self):
        if QMessageBox.question(
            self, "Onay", "Transfer geçmişi silinsin mi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) == QMessageBox.StandardButton.Yes:
            self.table.setRowCount(0)
            self.count_lbl.setText("0 kayıt")
            self.clear_btn.setEnabled(False)
            self.history_cleared = True
            save_history([])


class ConflictDialog(QDialog):
    """Çakışan dosya/klasör adı için Üzerine Yaz / Yeniden Adlandır / Atla seçimi."""
    def __init__(self, item_name, is_folder=False, allow_apply_all=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dosya Adı Çakışması")
        self.setMinimumWidth(440)
        self.choice = "rename"
        self.apply_all = False

        self.setStyleSheet("""
            QDialog { background-color: #ffffff; }
            QLabel { color: #2d3436; font-size: 13px; }
            QPushButton {
                background-color: #f1f3f5; color: #2d3436; border: 1px solid #dee2e6;
                border-radius: 8px; padding: 8px 14px; font-weight: bold;
            }
            QPushButton:hover { background-color: #e9ecef; }
            QPushButton#PrimaryBtn {
                background-color: #0984e3; color: white; border: none;
            }
            QPushButton#PrimaryBtn:hover { background-color: #0773c5; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 18)
        layout.setSpacing(14)

        kind = "klasör" if is_folder else "dosya"
        lbl = QLabel(
            f"İndirme konumunda <b>{item_name}</b> adlı {kind} zaten mevcut.<br>"
            f"Ne yapmak istersiniz?"
        )
        lbl.setWordWrap(True)
        layout.addWidget(lbl)

        self.apply_cb = QCheckBox("Bu seçimi diğer çakışmalara da uygula")
        self.apply_cb.setVisible(allow_apply_all)
        layout.addWidget(self.apply_cb)

        btn_row = QHBoxLayout()
        rename_btn = QPushButton("Yeniden Adlandır (1)")
        rename_btn.setObjectName("PrimaryBtn")
        rename_btn.clicked.connect(lambda: self._choose("rename"))

        overwrite_btn = QPushButton("Üzerine Yaz")
        overwrite_btn.clicked.connect(lambda: self._choose("overwrite"))

        skip_btn = QPushButton("Atla")
        skip_btn.clicked.connect(lambda: self._choose("skip"))

        btn_row.addWidget(rename_btn)
        btn_row.addWidget(overwrite_btn)
        btn_row.addWidget(skip_btn)
        layout.addLayout(btn_row)

    def _choose(self, action):
        self.choice = action
        self.apply_all = self.apply_cb.isChecked()
        self.accept()


class TransferItem(QFrame):
    cancel_requested = pyqtSignal(str)

    def __init__(self, transfer_id, file_name, target_name, file_size=0, is_sender=True):
        super().__init__()
        self.transfer_id = transfer_id
        self.file_name = file_name
        self.target_name = target_name
        self.file_size = file_size
        self.is_sender = is_sender
        self.state = "waiting"
        self.setObjectName("TransferItem")
        self.setStyleSheet("""
            QFrame#TransferItem {
                background-color: #ffffff; border: 1px solid #e9ecef;
                border-radius: 12px; margin: 5px; padding: 15px;
            }
        """)
        layout = QVBoxLayout(self)

        self.info_label = QLabel()
        self.info_label.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.info_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setStyleSheet("""
            QProgressBar { border: none; background-color: #e9ecef; height: 8px; border-radius: 4px; text-align: center; }
            QProgressBar::chunk { background-color: #0984e3; border-radius: 4px; }
        """)
        layout.addWidget(self.progress_bar)

        stats_layout = QHBoxLayout()
        self.speed_label = QLabel("0 KB/s")
        self.speed_label.setStyleSheet("color: #0984e3; font-weight: bold;")
        self.eta_label = QLabel("Kalan: --")
        self.eta_label.setStyleSheet("color: #636e72;")
        stats_layout.addWidget(self.speed_label)
        stats_layout.addStretch()
        stats_layout.addWidget(self.eta_label)
        layout.addLayout(stats_layout)

        self.cancel_btn = QPushButton("İptal Et")
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setStyleSheet("""
            QPushButton { background-color: #ff7675; color: white; border-radius: 6px; padding: 6px; font-weight: bold; }
            QPushButton:hover { background-color: #d63031; }
        """)
        self.cancel_btn.clicked.connect(lambda: self.cancel_requested.emit(self.transfer_id))
        layout.addWidget(self.cancel_btn)

        self.set_state("waiting")

    def set_state(self, state, message=""):
        self.state = state
        direction = "Giden" if self.is_sender else "Gelen"

        states = {
            "waiting": ("#f39c12", f"{direction} • Onay bekleniyor... ({self.target_name})"),
            "zipping": ("#6c5ce7", f"{direction} • Klasör sıkıştırılıyor... ({self.target_name})"),
            "transferring": ("#0984e3", f"{direction} • Aktarılıyor... ({self.target_name})"),
            "completed": ("#2ecc71", f"{direction} • Tamamlandı"),
            "cancelled": ("#f39c12", f"{direction} • İptal Edildi"),
            "rejected": ("#e74c3c", f"{direction} • Reddedildi"),
            "skipped": ("#636e72", f"{direction} • Atlandı"),
            "error": ("#e74c3c", f"{direction} • Hata: {message}"),
        }

        color, text = states.get(state, ("#636e72", state))
        info = (
            f"<span style='font-size: 14px; font-weight: bold; color: #2d3436;'>{self.file_name}</span><br>"
            f"<span style='color: {color};'>{text}</span>"
        )
        self.info_label.setText(info)

        if state in ("completed", "cancelled", "rejected", "skipped", "error"):
            self.cancel_btn.show()
            self.cancel_btn.setText("Temizle")
            color_map = {
                "completed": "#2ecc71",
                "cancelled": "#ff7675",
                "rejected": "#ff7675",
                "skipped": "#636e72",
                "error": "#ff7675"
            }
            self.cancel_btn.setStyleSheet(
                f"background-color: {color_map.get(state, '#ff7675')}; color: white; border-radius: 6px; padding: 6px; font-weight: bold;"
            )

    def update_stats(self, current, total, speed):
        percent = int((current / total) * 100) if total > 0 else 100
        self.progress_bar.setValue(percent)

        if speed > 1024 * 1024:
            self.speed_label.setText(f"{speed / (1024 * 1024):.2f} MB/s")
        else:
            self.speed_label.setText(f"{speed / 1024:.2f} KB/s")

        if speed > 0:
            remaining = (total - current) / speed
            mins, secs = divmod(int(remaining), 60)
            self.eta_label.setText(f"Kalan: {mins:02d}:{secs:02d}")
        else:
            self.eta_label.setText("Kalan: --")


class BatchTransferThread(QThread):
    progress = pyqtSignal(str, int, int, float)
    status_update = pyqtSignal(str, str)
    batch_finished = pyqtSignal(dict)

    def __init__(self, nm, batch_id, target_ip, items):
        super().__init__()
        self.nm = nm
        self.batch_id = batch_id
        self.target_ip = target_ip
        self.items = items

    def run(self):
        results = self.nm.send_batch(
            self.batch_id,
            self.target_ip,
            self.items,
            self.update_progress,
            self.emit_status
        )
        self.batch_finished.emit(results)

    def update_progress(self, t_id, sent, total, speed):
        self.progress.emit(t_id, sent, total, speed)

    def emit_status(self, t_id, status):
        self.status_update.emit(t_id, status)


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle(f"Ayarlar ({APP_VERSION})")
        self.setFixedSize(580, 620)
        self.setStyleSheet("""
            QDialog { background-color: #ffffff; }
            QFrame#SectionBox {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
            QLabel {
                background-color: transparent;
                border: none;
                color: #1e293b;
                font-family: 'Segoe UI', -apple-system, sans-serif;
                font-size: 13px;
            }
            QLabel#TitleLabel { font-size: 16px; font-weight: bold; color: #0984e3; }
            QLabel#SectionHeader { font-size: 13px; font-weight: bold; color: #1e293b; }
            QLabel#PathLabel {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 7px 10px;
                color: #0f172a;
                font-size: 12px;
                font-weight: 500;
            }
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 7px 10px;
                color: #0f172a;
                font-size: 13px;
            }
            QListWidget {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
            }
            QPushButton {
                background-color: #f1f5f9;
                color: #1e293b;
                border-radius: 6px;
                padding: 7px 16px;
                font-weight: 600;
                font-size: 12px;
                border: 1px solid #cbd5e1;
            }
            QPushButton:hover { background-color: #e2e8f0; color: #0f172a; }
            QPushButton#PrimaryBtn {
                background-color: #0984e3; color: white; border: none;
            }
            QPushButton#PrimaryBtn:hover { background-color: #0773c5; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 22, 25, 20)
        layout.setSpacing(14)

        title = QLabel(f"Ağ Dosya Sistemi Ayarları ({APP_VERSION})")
        title.setObjectName("TitleLabel")
        layout.addWidget(title)

        # Custom Device Name Box
        name_box = QFrame()
        name_box.setObjectName("SectionBox")
        n_layout = QVBoxLayout(name_box)
        n_layout.setContentsMargins(15, 12, 15, 12)
        n_layout.setSpacing(8)

        lbl_name = QLabel("Ağda Görünecek Cihaz Adı:")
        lbl_name.setObjectName("SectionHeader")
        n_layout.addWidget(lbl_name)

        name_row = QHBoxLayout()
        self.name_input = QLineEdit(self.parent_window.nm.device_name)
        self.name_input.setPlaceholderText("Örn: Ofis-PC")
        name_row.addWidget(self.name_input)

        save_name_btn = QPushButton("Kaydet")
        save_name_btn.setObjectName("PrimaryBtn")
        save_name_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_name_btn.clicked.connect(self.save_device_name)
        name_row.addWidget(save_name_btn)
        n_layout.addLayout(name_row)
        layout.addWidget(name_box)

        # Download Path Box
        box = QFrame()
        box.setObjectName("SectionBox")
        b_layout = QVBoxLayout(box)
        b_layout.setContentsMargins(15, 12, 15, 12)
        b_layout.setSpacing(8)

        lbl_sec = QLabel("Varsayılan İndirme Klasörü:")
        lbl_sec.setObjectName("SectionHeader")
        b_layout.addWidget(lbl_sec)

        path_row = QHBoxLayout()
        self.path_lbl = QLabel(self.parent_window.nm.download_path)
        self.path_lbl.setObjectName("PathLabel")
        self.path_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        path_row.addWidget(self.path_lbl)

        change_btn = QPushButton("Gözat...")
        change_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        change_btn.clicked.connect(self.choose_path)
        path_row.addWidget(change_btn)
        b_layout.addLayout(path_row)
        layout.addWidget(box)

        # Trusted Devices Box
        trust_box = QFrame()
        trust_box.setObjectName("SectionBox")
        t_layout = QVBoxLayout(trust_box)
        t_layout.setContentsMargins(15, 12, 15, 12)
        t_layout.setSpacing(8)

        lbl_trust = QLabel("Güvenilen Cihazlar (Otomatik Kabul):")
        lbl_trust.setObjectName("SectionHeader")
        t_layout.addWidget(lbl_trust)

        self.trust_list = QListWidget()
        self.trust_list.setMaximumHeight(110)
        self._refresh_trust_list()
        t_layout.addWidget(self.trust_list)

        trust_btn_row = QHBoxLayout()
        trust_btn_row.addStretch()
        remove_trust_btn = QPushButton("Seçili Cihazı Güvenden Çıkar")
        remove_trust_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        remove_trust_btn.clicked.connect(self.remove_trusted)
        trust_btn_row.addWidget(remove_trust_btn)
        t_layout.addLayout(trust_btn_row)
        layout.addWidget(trust_box)

        # GitHub Update Check Box (Ertelemeden bağımsız her zaman kontrol eder)
        upd_box = QFrame()
        upd_box.setObjectName("SectionBox")
        u_layout = QVBoxLayout(upd_box)
        u_layout.setContentsMargins(15, 12, 15, 12)
        u_layout.setSpacing(8)

        lbl_upd = QLabel("GitHub Güncelleme Kontrolü:")
        lbl_upd.setObjectName("SectionHeader")
        u_layout.addWidget(lbl_upd)

        repo_row = QHBoxLayout()
        cfg = load_config()
        self.repo_input = QLineEdit(cfg.get("github_repo", DEFAULT_GITHUB_REPO))
        self.repo_input.setPlaceholderText("kullanici/repo-adi")
        repo_row.addWidget(self.repo_input)

        self.check_upd_btn = QPushButton("Güncellemeleri Denetle")
        self.check_upd_btn.setObjectName("PrimaryBtn")
        self.check_upd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_upd_btn.clicked.connect(self.check_updates_now)
        repo_row.addWidget(self.check_upd_btn)
        u_layout.addLayout(repo_row)

        upd_status_row = QHBoxLayout()
        self.upd_status_lbl = QLabel(f"Mevcut sürüm: {APP_VERSION}")
        self.upd_status_lbl.setStyleSheet("color: #64748b; font-size: 12px;")
        upd_status_row.addWidget(self.upd_status_lbl)
        upd_status_row.addStretch()

        self.upd_download_btn = QPushButton("İndir")
        self.upd_download_btn.setObjectName("PrimaryBtn")
        self.upd_download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.upd_download_btn.hide()
        self._latest_release_url = ""
        self.upd_download_btn.clicked.connect(lambda: webbrowser.open(self._latest_release_url))
        upd_status_row.addWidget(self.upd_download_btn)
        u_layout.addLayout(upd_status_row)
        layout.addWidget(upd_box)

        # Bottom buttons
        btn_bar = QHBoxLayout()
        version_lbl = QLabel(f"Güncel Sürüm: <b>{APP_VERSION}</b>")
        version_lbl.setStyleSheet("color: #64748b; font-size: 12px;")
        btn_bar.addWidget(version_lbl)
        btn_bar.addStretch()
        close_btn = QPushButton("Kapat")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_bar.addWidget(close_btn)
        layout.addLayout(btn_bar)

    def _refresh_trust_list(self):
        self.trust_list.clear()
        trusted = self.parent_window.trusted_devices
        if not trusted:
            item = QListWidgetItem("Henüz güvenilen cihaz eklenmedi.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.trust_list.addItem(item)
        else:
            for dev_id, dev_name in trusted.items():
                item = QListWidgetItem(f"{dev_name} ({dev_id})")
                item.setData(Qt.ItemDataRole.UserRole, dev_id)
                self.trust_list.addItem(item)

    def remove_trusted(self):
        current = self.trust_list.currentItem()
        if not current:
            return
        dev_id = current.data(Qt.ItemDataRole.UserRole)
        if dev_id and dev_id in self.parent_window.trusted_devices:
            del self.parent_window.trusted_devices[dev_id]
            cfg = load_config()
            cfg["trusted_devices"] = self.parent_window.trusted_devices
            save_config(cfg)
            self._refresh_trust_list()
            self.parent_window.update_peer_list(self.parent_window.nm.peers)

    def save_device_name(self):
        new_name = self.name_input.text().strip()
        if not new_name:
            QMessageBox.warning(self, "Geçersiz Ad", "Cihaz adı boş olamaz.")
            return
        self.parent_window.update_device_name(new_name)
        QMessageBox.information(self, "Kaydedildi", f"Cihaz adınız '{new_name}' olarak güncellendi.")

    def check_updates_now(self):
        repo = self.repo_input.text().strip() or DEFAULT_GITHUB_REPO
        cfg = load_config()
        cfg["github_repo"] = repo
        save_config(cfg)

        self.check_upd_btn.setEnabled(False)
        self.upd_download_btn.hide()
        self.upd_status_lbl.setText("GitHub kontrol ediliyor...")
        self.upd_status_lbl.setStyleSheet("color: #0984e3; font-size: 12px;")

        self._upd_thread = UpdateCheckerThread(repo)
        self._upd_thread.result_ready.connect(self._on_update_result)
        self._upd_thread.start()

    @pyqtSlot(dict)
    def _on_update_result(self, res):
        self.check_upd_btn.setEnabled(True)
        if res.get("error"):
            self.upd_status_lbl.setText(f"Kontrol edilemedi ({res['error']})")
            self.upd_status_lbl.setStyleSheet("color: #e17055; font-size: 12px;")
            return

        if res.get("has_update"):
            latest = res["latest_version"]
            self._latest_release_url = res["url"]
            self.upd_status_lbl.setText(f"Yeni sürüm mevcut: {APP_VERSION} → {latest}")
            self.upd_status_lbl.setStyleSheet("color: #00b894; font-weight: bold; font-size: 12px;")
            self.upd_download_btn.show()
        elif res.get("note"):
            self.upd_status_lbl.setText(f"{res['note']} ({APP_VERSION})")
            self.upd_status_lbl.setStyleSheet("color: #64748b; font-size: 12px;")
        else:
            self.upd_status_lbl.setText(f"Güncel sürümü kullanıyorsunuz ({APP_VERSION}).")
            self.upd_status_lbl.setStyleSheet("color: #00b894; font-size: 12px;")

    def choose_path(self):
        new_path = QFileDialog.getExistingDirectory(self, "İndirme Klasörü Seç", self.parent_window.nm.download_path)
        if new_path:
            self.parent_window.nm.download_path = new_path
            self.path_lbl.setText(new_path)
            self.parent_window.path_label.setText(new_path)
            cfg = load_config()
            cfg["download_path"] = new_path
            save_config(cfg)


class AgDosyaSistemi(QMainWindow):
    peer_updated = pyqtSignal(dict)
    incoming_batch_req = pyqtSignal(str, str, str, str, list, object, dict)
    recv_progress = pyqtSignal(str, str, int, int, float)
    recv_status = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        cfg = load_config()
        self.trusted_devices = cfg.get("trusted_devices", {})
        device_name = cfg.get("device_name") or socket.gethostname()
        device_id = cfg.get("device_id")
        download_path = cfg.get("download_path")

        self.nm = NetworkManager(device_name, device_id=device_id, download_path=download_path)

        self.active_transfers_ui = {}
        self.active_threads = []
        self.staged_paths = []
        self.selected_peer_id = None
        self.transfer_history = load_history()
        self.init_ui()
        self.setAcceptDrops(True)
        self.init_tray()

        self.peer_updated.connect(self.update_peer_list)
        self.incoming_batch_req.connect(self.handle_incoming_batch)
        self.recv_progress.connect(self.update_recv_ui)
        self.recv_status.connect(self.handle_recv_status)

        self.nm.start_discovery(lambda p: self.peer_updated.emit(p))
        self.nm.start_receiver(
            self.batch_req_wrapper,
            lambda i, n, r, t, s: self.recv_progress.emit(i, n, r, t, s),
            lambda i, st: self.recv_status.emit(i, st)
        )

        # Başlangıçta GitHub güncelleme kontrolü
        QTimer.singleShot(1500, self.check_startup_update)

    def init_tray(self):
        if os.path.exists(APP_ICON_PATH):
            self.tray_icon = QIcon(APP_ICON_PATH)
        else:
            pixmap = QPixmap(64, 64)
            pixmap.fill(QColor("#0984e3"))
            painter = QPainter(pixmap)
            painter.setPen(Qt.GlobalColor.white)
            painter.setFont(QFont("Segoe UI", 24, QFont.Weight.Bold))
            painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "N")
            painter.end()
            self.tray_icon = QIcon(pixmap)
        self.setWindowIcon(self.tray_icon)

    def notify(self, title, message):
        if sys.platform == "win32":
            try:
                winsound.PlaySound("SystemAsterisk", winsound.SND_ALIAS | winsound.SND_ASYNC)
            except Exception:
                winsound.Beep(800, 300)
        try:
            from PyQt6.QtWidgets import QSystemTrayIcon
            if QSystemTrayIcon.isSystemTrayAvailable():
                tray = QSystemTrayIcon()
                tray.setIcon(self.tray_icon)
                tray.show()
                tray.showMessage(title, message, QIcon(self.tray_icon), 5000)
                QTimer.singleShot(6000, tray.hide)
        except Exception:
            pass

    def update_device_name(self, new_name):
        self.nm.device_name = new_name
        self.status_info.setText(
            f"Sizin Cihazınız: <b>{self.nm.device_name}</b><br>"
            f"<span style='color: #0984e3;'>{self.nm.get_my_ip()}</span>"
        )
        cfg = load_config()
        cfg["device_name"] = new_name
        save_config(cfg)

    def add_to_history(self, file_name, target_name, file_size, is_sender, status):
        entry = {
            "file_name": file_name,
            "target_name": target_name,
            "size": file_size,
            "is_sender": is_sender,
            "status": status,
            "time": datetime.now().strftime("%d.%m.%Y %H:%M")
        }
        self.transfer_history.append(entry)
        save_history(self.transfer_history)

    def show_history(self):
        dlg = HistoryDialog(self.transfer_history, self)
        dlg.exec()
        if dlg.history_cleared:
            self.transfer_history = []

    def show_settings(self):
        dlg = SettingsDialog(self)
        dlg.exec()

    def init_ui(self):
        self.setWindowTitle(f"AĞ DOSYA SİSTEMİ {APP_VERSION}")
        self.setMinimumSize(980, 660)
        self.setStyleSheet("""
            QMainWindow { background-color: #ffffff; }
            QWidget#Central { background-color: #ffffff; }
            QFrame#Sidebar { background-color: #f8f9fa; border-right: 1px solid #e9ecef; }
            QFrame#MainArea { background-color: #ffffff; }
            QLabel { color: #2d3436; }
            QPushButton { color: #2d3436; }
            QPushButton#ActionBtn {
                background-color: #0984e3; color: white; border-radius: 12px;
                padding: 14px 22px; font-weight: bold; font-size: 14px;
            }
            QPushButton#ActionBtn:hover { background-color: #0773c5; }
            QPushButton#SecondaryBtn {
                background-color: #f1f3f5; color: #2d3436; border-radius: 8px;
                padding: 8px 14px; font-weight: bold; border: 1px solid #dee2e6;
            }
            QPushButton#SecondaryBtn:hover { background-color: #e9ecef; border-color: #adb5bd; }
            QScrollBar:vertical { background: #f1f3f5; width: 8px; border-radius: 4px; }
            QScrollBar::handle:vertical { background: #ced4da; border-radius: 4px; min-height: 30px; }
            QScrollBar::handle:vertical:hover { background: #adb5bd; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)

        central = QWidget()
        central.setObjectName("Central")
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # --- SIDEBAR ---
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(290)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(15, 25, 15, 25)

        side_layout.addWidget(QLabel("ÇEVRİMİÇİ CİHAZLAR"))
        self.peer_list = QListWidget()
        self.peer_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.peer_list.customContextMenuRequested.connect(self.show_peer_context_menu)
        self.peer_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item {
                color: #2d3436; background: #ffffff; border-radius: 12px; margin-bottom: 8px; padding: 12px;
                border: 1px solid #dfe6e9;
            }
            QListWidget::item:selected {
                color: #0984e3; background: #e3f2fd; border: 2px solid #0984e3;
            }
        """)
        side_layout.addWidget(self.peer_list)

        self.empty_peer_label = QLabel("Cihaz aranıyor...\nLütfen diğer bilgisayarda\nuygulamayı açın.")
        self.empty_peer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_peer_label.setStyleSheet("color: #636e72; font-style: italic; margin-top: 20px;")
        side_layout.addWidget(self.empty_peer_label)

        side_layout.addStretch()

        # Güncelleme Bildirim Kartı (Ayarlar butonunun hemen üstünde)
        self.update_banner = QFrame()
        self.update_banner.setStyleSheet("""
            QFrame {
                background-color: #e8f4fd;
                border: 1px solid #74b9ff;
                border-radius: 12px;
                padding: 10px;
            }
        """)
        ub_layout = QVBoxLayout(self.update_banner)
        ub_layout.setContentsMargins(10, 10, 10, 10)
        ub_layout.setSpacing(6)

        ub_title = QLabel("Güncelleme Mevcut")
        ub_title.setStyleSheet("font-weight: bold; color: #0984e3; font-size: 13px; border: none;")
        ub_layout.addWidget(ub_title)

        self.update_ver_label = QLabel(f"{APP_VERSION} → v2.1.0")
        self.update_ver_label.setStyleSheet("color: #2d3436; font-size: 12px; font-weight: 600; border: none;")
        ub_layout.addWidget(self.update_ver_label)

        ub_btns = QHBoxLayout()
        ub_btns.setSpacing(6)
        self.ub_download_btn = QPushButton("İndir")
        self.ub_download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ub_download_btn.setStyleSheet(
            "background-color: #0984e3; color: white; border: none; border-radius: 6px; padding: 6px 10px; font-weight: bold; font-size: 11px;"
        )
        self.ub_download_btn.clicked.connect(self.download_update)
        ub_btns.addWidget(self.ub_download_btn)

        self.ub_snooze_btn = QPushButton("Ertele")
        self.ub_snooze_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ub_snooze_btn.setStyleSheet(
            "background-color: #ffffff; color: #636e72; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px 10px; font-weight: bold; font-size: 11px;"
        )
        self.ub_snooze_btn.clicked.connect(self.snooze_update)
        ub_btns.addWidget(self.ub_snooze_btn)
        ub_layout.addLayout(ub_btns)

        self.update_banner.hide()
        self._pending_update_url = ""
        side_layout.addWidget(self.update_banner)
        side_layout.addSpacing(8)

        settings_side_btn = QPushButton("AYARLAR")
        settings_side_btn.setObjectName("SecondaryBtn")
        settings_side_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_side_btn.clicked.connect(self.show_settings)
        side_layout.addWidget(settings_side_btn)

        layout.addWidget(sidebar)

        # --- MAIN AREA ---
        main_frame = QFrame()
        main_frame.setObjectName("MainArea")
        main_layout = QVBoxLayout(main_frame)
        main_layout.setContentsMargins(30, 30, 30, 30)

        # Header / Status
        status_card = QFrame()
        status_card.setStyleSheet("background-color: #f8f9fa; border: 1px solid #e9ecef; border-radius: 12px; padding: 15px;")
        status_layout = QHBoxLayout(status_card)

        self.status_info = QLabel(
            f"Sizin Cihazınız: <b>{self.nm.device_name}</b><br>"
            f"<span style='color: #0984e3;'>{self.nm.get_my_ip()}</span>"
        )
        status_layout.addWidget(self.status_info)
        status_layout.addStretch()

        main_layout.addWidget(status_card)
        main_layout.addSpacing(20)

        # Download path quick info
        settings_row = QHBoxLayout()
        settings_row.addWidget(QLabel("<b>İndirme Konumu:</b>"))
        self.path_label = QLabel(self.nm.download_path)
        self.path_label.setStyleSheet("background: #f1f2f6; padding: 8px; border-radius: 5px; color: #2d3436;")
        self.path_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        settings_row.addWidget(self.path_label)

        change_btn = QPushButton("Değiştir")
        change_btn.setObjectName("SecondaryBtn")
        change_btn.clicked.connect(self.change_download_path)
        settings_row.addWidget(change_btn)
        main_layout.addLayout(settings_row)

        main_layout.addSpacing(20)

        # Transfer List
        main_layout.addWidget(QLabel("AKTİF TRANSFERLER"))
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: 2px solid #e9ecef; border-radius: 16px; }")
        self.scroll.viewport().setStyleSheet("background-color: #ffffff;")

        self.transfer_container = QWidget()
        self.transfer_container.setStyleSheet("background: #ffffff;")
        self.transfer_layout = QVBoxLayout(self.transfer_container)
        self.transfer_layout.addStretch()

        self.staged_box = QFrame()
        self.staged_box.setStyleSheet("""
            QFrame {
                background-color: #f0f7ff; border: 1px dashed #0984e3;
                border-radius: 12px; padding: 10px;
            }
        """)
        self.staged_box_layout = QVBoxLayout(self.staged_box)
        self.staged_box_layout.setSpacing(6)
        staged_header = QHBoxLayout()
        self.staged_title = QLabel("Gönderilmeye Hazır Öğeler (0)")
        self.staged_title.setStyleSheet("font-weight: bold; color: #0984e3; border: none;")
        staged_header.addWidget(self.staged_title)
        staged_header.addStretch()
        clear_staged_btn = QPushButton("Listeyi Temizle")
        clear_staged_btn.setStyleSheet("background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; padding: 4px 10px; font-size: 11px;")
        clear_staged_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_staged_btn.clicked.connect(self.clear_staged_items)
        staged_header.addWidget(clear_staged_btn)
        self.staged_box_layout.addLayout(staged_header)
        self.staged_items_layout = QVBoxLayout()
        self.staged_box_layout.addLayout(self.staged_items_layout)
        self.staged_box.hide()
        self.transfer_layout.insertWidget(0, self.staged_box)

        self.drop_hint = QPushButton("Dosya veya Klasörleri Buraya Sürükle Bırak\nveya\nDosya Seçmek İçin Tıkla")
        self.drop_hint.setCursor(Qt.CursorShape.PointingHandCursor)
        self.drop_hint.setMinimumHeight(180)
        self.drop_hint.setStyleSheet("""
            QPushButton {
                color: #636e72; font-size: 17px; font-weight: 600;
                background: #f1f3f5; border: 2px dashed #b2bec3;
                border-radius: 16px; padding: 30px;
            }
            QPushButton:hover {
                color: #0984e3; background: #e3f2fd;
                border: 2px dashed #0984e3;
            }
        """)
        self.drop_hint.clicked.connect(self.pick_files_to_stage)
        self.transfer_layout.insertWidget(1, self.drop_hint)

        self.scroll.setWidget(self.transfer_container)
        main_layout.addWidget(self.scroll)

        # Footer Actions
        footer = QHBoxLayout()
        self.history_btn = QPushButton("GEÇMİŞ")
        self.history_btn.setObjectName("SecondaryBtn")
        self.history_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.history_btn.clicked.connect(self.show_history)
        footer.addWidget(self.history_btn)

        footer.addStretch()

        self.clear_completed_btn = QPushButton("TEMİZLE")
        self.clear_completed_btn.setObjectName("SecondaryBtn")
        self.clear_completed_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_completed_btn.clicked.connect(self.clear_completed_transfers)
        footer.addWidget(self.clear_completed_btn)

        self.send_btn = QPushButton("DOSYA GÖNDER")
        self.send_btn.setObjectName("ActionBtn")
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self.manual_send)
        footer.addWidget(self.send_btn)
        main_layout.addLayout(footer)

        layout.addWidget(main_frame)

    def check_startup_update(self):
        cfg = load_config()
        snooze_until = cfg.get("update_snooze_until", 0)
        if time.time() < snooze_until:
            return
        repo = cfg.get("github_repo", DEFAULT_GITHUB_REPO)
        self._startup_upd_thread = UpdateCheckerThread(repo)
        self._startup_upd_thread.result_ready.connect(self._on_startup_update_result)
        self._startup_upd_thread.start()

    @pyqtSlot(dict)
    def _on_startup_update_result(self, res):
        if res.get("has_update"):
            self._pending_update_url = res.get("url", "")
            self.update_ver_label.setText(f"{APP_VERSION} → {res['latest_version']}")
            self.update_banner.show()

    def download_update(self):
        if self._pending_update_url:
            webbrowser.open(self._pending_update_url)

    def snooze_update(self):
        cfg = load_config()
        cfg["update_snooze_until"] = time.time() + UPDATE_SNOOZE_SECONDS
        save_config(cfg)
        self.update_banner.hide()

    def show_peer_context_menu(self, pos):
        item = self.peer_list.itemAt(pos)
        if not item:
            return
        pid = item.data(Qt.ItemDataRole.UserRole)
        if not pid or pid not in self.nm.peers:
            return
        menu = QMenu(self)
        is_trusted = pid in self.trusted_devices
        action_text = "Güvenden Çıkar" if is_trusted else "Güvenilir Cihaz Yap (Otomatik Kabul)"
        act = menu.addAction(action_text)
        chosen = menu.exec(self.peer_list.mapToGlobal(pos))
        if chosen == act:
            self._toggle_peer_trust(pid)

    def _toggle_peer_trust(self, pid):
        if pid in self.trusted_devices:
            del self.trusted_devices[pid]
        else:
            peer_name = self.nm.peers.get(pid, {}).get("name", pid)
            self.trusted_devices[pid] = peer_name
        cfg = load_config()
        cfg["trusted_devices"] = self.trusted_devices
        save_config(cfg)
        self.update_peer_list(self.nm.peers)

    def clear_completed_transfers(self):
        to_remove = [
            tid for tid, ui in self.active_transfers_ui.items()
            if ui.state in ("completed", "cancelled", "rejected", "skipped", "error")
        ]
        if not to_remove:
            QMessageBox.information(self, "Bilgi", "Temizlenecek tamamlanmış transfer bulunamadı.")
            return
        for tid in to_remove:
            ui = self.active_transfers_ui[tid]
            ui.setParent(None)
            del self.active_transfers_ui[tid]
        if not self.active_transfers_ui and not self.staged_paths:
            self.drop_hint.show()

    def _get_selected_peer(self):
        try:
            current = self.peer_list.currentItem()
            if current:
                self.selected_peer_id = current.data(Qt.ItemDataRole.UserRole)
        except RuntimeError:
            self.selected_peer_id = None

        if not self.selected_peer_id or self.selected_peer_id not in self.nm.peers:
            QMessageBox.warning(self, "Cihaz Seçilmedi", "Lütfen önce sol taraftan hedef cihazı seçin!")
            return None
        pid = self.selected_peer_id
        return pid, self.nm.peers[pid]['ip'], self.nm.peers[pid]['name']

    @staticmethod
    def _calc_path_size(path):
        if os.path.isfile(path):
            return os.path.getsize(path)
        total = 0
        for root, _, files in os.walk(path):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        return total

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def _refresh_staged_ui(self):
        while self.staged_items_layout.count():
            child = self.staged_items_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        if not self.staged_paths:
            self.staged_box.hide()
            if not self.active_transfers_ui:
                self.drop_hint.show()
            return

        self.drop_hint.hide()
        self.staged_box.show()
        total_size = sum(self._calc_path_size(p) for p in self.staged_paths)
        size_mb = total_size / (1024 * 1024)
        self.staged_title.setText(
            f"Gönderilmeye Hazır Öğeler ({len(self.staged_paths)} öğe • {size_mb:.2f} MB)"
        )

        for p in self.staged_paths:
            row = QWidget()
            row_l = QHBoxLayout(row)
            row_l.setContentsMargins(4, 2, 4, 2)
            name = os.path.basename(os.path.normpath(p))
            display = f"{name} (Klasör)" if os.path.isdir(p) else name
            lbl = QLabel(display)
            lbl.setStyleSheet("color: #2d3436; font-size: 12px; border: none;")
            row_l.addWidget(lbl)
            row_l.addStretch()
            rm_btn = QPushButton("✕")
            rm_btn.setFixedSize(22, 22)
            rm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            rm_btn.setStyleSheet("background: #fee2e2; color: #dc2626; border: none; border-radius: 11px; font-weight: bold;")
            rm_btn.clicked.connect(lambda _, path=p: self.remove_staged_item(path))
            row_l.addWidget(rm_btn)
            self.staged_items_layout.addWidget(row)

    def add_to_stage(self, paths):
        added = False
        for p in paths:
            if os.path.exists(p) and p not in self.staged_paths:
                self.staged_paths.append(p)
                added = True
        if added:
            self._refresh_staged_ui()

    def remove_staged_item(self, path):
        if path in self.staged_paths:
            self.staged_paths.remove(path)
            self._refresh_staged_ui()

    def clear_staged_items(self):
        self.staged_paths.clear()
        self._refresh_staged_ui()

    def pick_files_to_stage(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Gönderilecek Dosyaları Seçin")
        if files:
            self.add_to_stage(files)

    def dropEvent(self, event: QDropEvent):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if os.path.exists(u.toLocalFile())]
        if paths:
            self.add_to_stage(paths)

    def manual_send(self):
        peer = self._get_selected_peer()
        if not peer:
            return
        target_id, target_ip, target_name = peer

        if self.staged_paths:
            paths_to_send = list(self.staged_paths)
            self.clear_staged_items()
            self.start_batch_transfer(target_id, target_ip, target_name, paths_to_send)
            return

        files, _ = QFileDialog.getOpenFileNames(self, "Gönderilecek Dosyaları Seçin")
        if not files:
            return

        if len(files) > 1:
            total_size = sum(os.path.getsize(f) for f in files if os.path.isfile(f))
            size_mb = total_size / (1024 * 1024)
            res = QMessageBox.question(
                self, "Toplu Gönderim",
                f"<b>{len(files)} dosya</b> gönderilecek.<br><br>"
                f"<b>Hedef:</b> {target_name}<br>"
                f"<b>Toplam Boyut:</b> {size_mb:.2f} MB<br><br>"
                f"Gönderilsin mi?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if res != QMessageBox.StandardButton.Yes:
                return

        self.start_batch_transfer(target_id, target_ip, target_name, files)

    def start_batch_transfer(self, target_id, target_ip, target_name, paths):
        batch_id = str(uuid.uuid4())[:8]
        items = []
        for path in paths:
            is_folder = os.path.isdir(path)
            display_name = os.path.basename(os.path.normpath(path))
            label_name = f"{display_name} (Klasör)" if is_folder else display_name
            size = self._calc_path_size(path)
            t_id = str(uuid.uuid4())[:8]

            item_ui = TransferItem(t_id, label_name, target_name, size, True)
            item_ui.cancel_requested.connect(self.cancel_transfer)
            self.transfer_layout.insertWidget(0, item_ui)
            self.active_transfers_ui[t_id] = item_ui
            self.drop_hint.hide()

            items.append({
                'id': t_id,
                'path': path,
                'is_folder': is_folder,
                'display_name': display_name
            })

        thread = BatchTransferThread(self.nm, batch_id, target_ip, items)
        thread.progress.connect(self.update_transfer_ui)
        thread.status_update.connect(self.handle_status_update)
        thread.batch_finished.connect(self.on_batch_finished)
        thread.finished.connect(lambda: self.cleanup_thread(thread))
        self.active_threads.append(thread)
        thread.start()

    def cleanup_thread(self, thread):
        if thread in self.active_threads:
            self.active_threads.remove(thread)

    def closeEvent(self, event):
        self.nm.running = False
        for thread in self.active_threads:
            thread.wait()
        event.accept()

    @pyqtSlot(dict)
    def update_peer_list(self, peers):
        try:
            current = self.peer_list.currentItem()
            if current:
                self.selected_peer_id = current.data(Qt.ItemDataRole.UserRole)
        except RuntimeError:
            pass

        self.peer_list.clear()
        if not peers:
            self.empty_peer_label.show()
            self.selected_peer_id = None
        else:
            self.empty_peer_label.hide()
            for pid, data in peers.items():
                is_trusted = pid in self.trusted_devices
                suffix = " [Güvenilir]" if is_trusted else ""
                item = QListWidgetItem(f"{data['name']}{suffix}\n{data['ip']}")
                item.setData(Qt.ItemDataRole.UserRole, pid)
                item.setSizeHint(QSize(0, 75))
                self.peer_list.addItem(item)
                if pid == self.selected_peer_id:
                    item.setSelected(True)
                    self.peer_list.setCurrentItem(item)

    @pyqtSlot(str, int, int, float)
    def update_transfer_ui(self, t_id, current, total, speed):
        if t_id in self.active_transfers_ui:
            self.active_transfers_ui[t_id].update_stats(current, total, speed)

    @pyqtSlot(dict)
    def on_batch_finished(self, results):
        completed_count = sum(1 for st in results.values() if st == "success")
        if completed_count > 0:
            self.notify("Transfer Tamamlandı", f"{completed_count} öğe başarıyla gönderildi.")

    def transfer_done(self, t_id, status):
        if t_id in self.active_transfers_ui:
            ui = self.active_transfers_ui[t_id]
            status_map = {
                "success": "completed",
                "completed": "completed",
                "cancelled": "cancelled",
                "rejected": "rejected",
                "skipped": "skipped",
            }
            final_status = status_map.get(status, "error")
            ui.set_state(final_status, status if final_status == "error" else "")
            self.add_to_history(ui.file_name, ui.target_name, ui.file_size, ui.is_sender, final_status)

    @pyqtSlot(str, str)
    def handle_status_update(self, t_id, status):
        if t_id not in self.active_transfers_ui:
            return
        if status == "zipping":
            self.active_transfers_ui[t_id].set_state("zipping")
        elif status == "approved":
            self.active_transfers_ui[t_id].set_state("transferring")
        elif status in ("success", "cancelled", "rejected", "skipped"):
            self.transfer_done(t_id, status)
        else:
            self.transfer_done(t_id, status)

    def cancel_transfer(self, t_id):
        if t_id in self.active_transfers_ui:
            ui = self.active_transfers_ui[t_id]
            if ui.state in ("completed", "cancelled", "rejected", "skipped", "error"):
                ui.setParent(None)
                del self.active_transfers_ui[t_id]
                if not self.active_transfers_ui and not self.staged_paths:
                    self.drop_hint.show()
            elif t_id in self.nm.active_transfers:
                self.nm.active_transfers[t_id]['cancel'] = True

    def batch_req_wrapper(self, batch_id, ip, sender_id, sender_name, files_info):
        event = threading.Event()
        result_holder = {}
        self.incoming_batch_req.emit(batch_id, ip, sender_id, sender_name, files_info, event, result_holder)
        event.wait()
        return result_holder.get('plan', {'approved': False})

    @pyqtSlot(str, str, str, str, list, object, dict)
    def handle_incoming_batch(self, batch_id, ip, sender_id, sender_name, files_info, event, result_holder):
        try:
            is_trusted = sender_id in self.trusted_devices
            total_size = sum(int(f.get('size', 0)) for f in files_info)
            total_mb = total_size / (1024 * 1024)

            if not is_trusted:
                preview_lines = []
                for f in files_info[:5]:
                    tag = " (Klasör)" if f.get('is_folder') else ""
                    preview_lines.append(f"• {f.get('display_name', f['name'])}{tag}")
                if len(files_info) > 5:
                    preview_lines.append(f"... ve {len(files_info) - 5} öğe daha")
                preview_html = "<br>".join(preview_lines)

                res = QMessageBox.question(
                    self,
                    "AĞ DOSYA SİSTEMİ - Gelen Transfer",
                    f"<b>{sender_name}</b> ({ip}) toplam <b>{total_mb:.2f} MB</b> boyutunda "
                    f"<b>{len(files_info)} öğe</b> göndermek istiyor:<br><br>"
                    f"{preview_html}<br><br>"
                    f"Kabul ediyor musunuz?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if res != QMessageBox.StandardButton.Yes:
                    result_holder['plan'] = {'approved': False}
                    return

            file_plans = {}
            apply_all_action = None

            for f in files_info:
                t_id = f['id']
                display_name = f.get('display_name', f['name'])
                is_folder = bool(f.get('is_folder', False))
                file_size = int(f['size'])
                save_path = os.path.join(self.nm.download_path, display_name)
                part_path = os.path.join(self.nm.download_path, f".{f['name']}.{file_size}.part")

                # Kaldığı yerden devam etme kontrolü
                offset = 0
                if os.path.exists(part_path):
                    part_size = os.path.getsize(part_path)
                    if 0 < part_size < file_size:
                        offset = part_size

                # Çakışan dosya adı yönetimi
                if os.path.exists(save_path):
                    if is_trusted:
                        action = "rename"
                    elif apply_all_action:
                        action = apply_all_action
                    else:
                        dlg = ConflictDialog(display_name, is_folder, len(files_info) > 1, self)
                        dlg.exec()
                        action = dlg.choice
                        if dlg.apply_all:
                            apply_all_action = action

                    if action == "skip":
                        file_plans[t_id] = {'action': 'skip', 'offset': 0}
                        continue
                    elif action == "rename":
                        save_path = get_unique_path(save_path, is_folder=is_folder)

                file_plans[t_id] = {
                    'action': 'accept',
                    'save_path': save_path,
                    'part_path': part_path,
                    'offset': offset
                }

                label_name = f"{display_name} (Klasör)" if is_folder else display_name
                item_ui = TransferItem(t_id, label_name, sender_name, file_size, False)
                item_ui.set_state("transferring")
                item_ui.cancel_btn.hide()
                if offset > 0:
                    item_ui.update_stats(offset, file_size, 0)
                self.transfer_layout.insertWidget(0, item_ui)
                self.active_transfers_ui[t_id] = item_ui
                self.drop_hint.hide()

            result_holder['plan'] = {'approved': True, 'files': file_plans}
        finally:
            event.set()

    @pyqtSlot(str, str, int, int, float)
    def update_recv_ui(self, t_id, name, recv, total, speed):
        if t_id in self.active_transfers_ui:
            self.active_transfers_ui[t_id].update_stats(recv, total, speed)

    @pyqtSlot(str, str)
    def handle_recv_status(self, t_id, status):
        if t_id in self.active_transfers_ui:
            ui = self.active_transfers_ui[t_id]
            self.transfer_done(t_id, status)
            if status == "completed":
                self.notify("Öğe Alındı", f"{ui.file_name} başarıyla indirildi.")

    def change_download_path(self):
        path = QFileDialog.getExistingDirectory(self, "İndirme Klasörünü Seç", self.nm.download_path)
        if path:
            self.nm.download_path = path
            self.path_label.setText(path)
            cfg = load_config()
            cfg["download_path"] = path
            save_config(cfg)
            QMessageBox.information(self, "Başarılı", "İndirme konumu güncellendi!")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("AĞ DOSYA SİSTEMİ")
    font = QFont("Segoe UI", 9)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)
    window = AgDosyaSistemi()
    window.show()
    sys.exit(app.exec())
