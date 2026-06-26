import sys
import os
import csv
import datetime
from dotenv import load_dotenv

import psycopg2
import psycopg2.extras
from PyQt5 import QtCore, QtGui, QtWidgets

from materials_inventory import Ui_MainWindow

load_dotenv()

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", 5432)),
    "dbname":   os.getenv("DB_NAME", "materialsMonitoring"),
    "user":     os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", ""),
}
PERFORMED_BY = os.getenv("APP_USER", "Admin")

_REQUIRED_ENV = ["DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"]

missing = [k for k in _REQUIRED_ENV if not os.getenv(k)]
if missing:
    raise EnvironmentError(
        f"Missing required environment variables: {', '.join(missing)}\n"
        f"Create a .env file or set them in your system environment."
    )

# STYLESHEET

APP_STYLE = """
/* ── Base ── */
QMainWindow, QWidget {
    background-color: #F7F8FA;
    color: #1A1D23;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    font-size: 13px;
}

/* ── Target your specific labels ── */
QLabel#lblSystemTitle {
    font-family: 'Segoe UI', sans-serif;
    font-size: 20px;
    font-weight: 700;
    color: #111827;
}

/* ── Menu Bar ── */
QMenuBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E5E7EB;
    padding: 2px 8px;
    color: #374151;
}
QMenuBar::item {
    background: transparent;
    padding: 6px 10px;
}
QMenuBar::item:selected {
    background-color: #F3F4F6;
    color: #111827;
}
QMenu {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    padding: 4px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.08);
}
QMenu::item {
    padding: 7px 14px;
    color: #374151;
}
QMenu::item:selected {
    background-color: #F0F4FF;
    color: #3B5BDB;
}
QMenu::separator {
    height: 1px;
    background-color: #E5E7EB;
    margin: 4px 0;
}

/* ── Status Bar ── */
QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #E5E7EB;
    color: #6B7280;
    padding: 4px 12px;
    font-size: 12px;
}

/* ── Tab Widget ── */
QTabWidget::pane {
    border: none;
    background-color: #F7F8FA;
}
QTabBar::tab {
    background: transparent;
    color: #6B7280;
    padding: 10px 20px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: 13px;
    font-weight: 500;
    min-width: 100px;
}
QTabBar::tab:selected {
    color: #3B5BDB;
    border-bottom: 2px solid #3B5BDB;
    background: transparent;
}
QTabBar::tab:hover:!selected {
    color: #374151;
    background-color: #F3F4F6;
}
QTabWidget > QWidget {
    background-color: #F7F8FA;
}

/* ── Tree Navigation ── */
QTreeWidget {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    padding: 4px;
    outline: none;
}
QTreeWidget::item {
    padding: 7px 8px;
    color: #374151;
}
QTreeWidget::item:selected {
    background-color: #EEF2FF;
    color: #3B5BDB;
}
QTreeWidget::item:hover:!selected {
    background-color: #F9FAFB;
}
QTreeWidget::branch {
    background: transparent;
}

/* ── Table Widget ── */
QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    gridline-color: transparent;
    alternate-background-color: #F9FAFB;
    selection-background-color: #EEF2FF;
    selection-color: #1A1D23;
    outline: none;
}
QTableWidget::item {
    padding: 10px 14px;
    border-bottom: 1px solid #F3F4F6;
    color: #374151;
}
QTableWidget::item:selected {
    background-color: #EEF2FF;
    color: #1A1D23;
}
QHeaderView::section {
    background-color: #F9FAFB;
    color: #6B7280;
    font-weight: 600;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    padding: 10px 14px;
    border: none;
    border-bottom: 1px solid #E5E7EB;
}
QHeaderView::section:first {
    border-top-left-radius: 8px;
}
QHeaderView {
    background-color: #F9FAFB;
}

/* ── Push Buttons ── */
QPushButton {
    background-color: #3B5BDB;
    color: #FFFFFF;
    border: none;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 500;
    min-height: 36px;
}
QPushButton:hover {
    background-color: #3451C7;
}
QPushButton:pressed {
    background-color: #2F4AB5;
}
QPushButton:disabled {
    background-color: #D1D5DB;
    color: #9CA3AF;
}

/* Secondary / outlined buttons */
QPushButton[class="secondary"] {
    background-color: #FFFFFF;
    color: #374151;
    border: 1px solid #D1D5DB;
}
QPushButton[class="secondary"]:hover {
    background-color: #F9FAFB;
    border-color: #9CA3AF;
}

/* Danger button */
QPushButton[class="danger"] {
    background-color: #DC2626;
}
QPushButton[class="danger"]:hover {
    background-color: #B91C1C;
}

/* ── Line Inputs ── */
QLineEdit {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    padding: 8px 12px;
    color: #1A1D23;
    font-size: 13px;
    min-height: 36px;
    selection-background-color: #DBEAFE;
}
QLineEdit:focus {
    border-color: #3B5BDB;
    background-color: #FAFBFF;
}
QLineEdit:disabled {
    background-color: #F9FAFB;
    color: #9CA3AF;
}
QLineEdit::placeholder {
    color: #9CA3AF;
}

/* ── Text Edit ── */
QTextEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    padding: 8px 12px;
    color: #1A1D23;
    font-size: 13px;
    selection-background-color: #DBEAFE;
}
QTextEdit:focus, QPlainTextEdit:focus {
    border-color: #3B5BDB;
}

/* ── Combo Box ── */
QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    padding: 8px 12px;
    color: #1A1D23;
    font-size: 13px;
    min-height: 36px;
    selection-background-color: #EEF2FF;
}
QComboBox:focus {
    border-color: #3B5BDB;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: right center;
    width: 28px;
    border: none;
}
QComboBox::down-arrow {
    image: none;
    width: 0;
    height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #6B7280;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    padding: 4px;
    selection-background-color: #EEF2FF;
    selection-color: #3B5BDB;
    outline: none;
}

/* ── Date Edit ── */
QDateEdit {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    padding: 8px 12px;
    color: #1A1D23;
    font-size: 13px;
    min-height: 36px;
}
QDateEdit:focus {
    border-color: #3B5BDB;
}
QDateEdit::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: right center;
    width: 28px;
    border: none;
}

/* ── Labels ── */
QLabel {
    color: #374151;
    background: transparent;
}

/* ── Group Box ── */
QGroupBox {
    border: 1px solid #E5E7EB;
    margin-top: 14px;
    padding: 14px;
    background-color: #FFFFFF;
    font-weight: 600;
    color: #111827;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: #374151;
    font-size: 12px;
    font-weight: 600;
    background-color: #FFFFFF;
}

/* ── Scroll Bars ── */
QScrollBar:vertical {
    background: #F9FAFB;
    width: 6px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #D1D5DB;

    min-height: 40px;
}
QScrollBar::handle:vertical:hover {
    background: #9CA3AF;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: #F9FAFB;
    height: 6px;

}
QScrollBar::handle:horizontal {
    background: #D1D5DB;

}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

/* ── Splitter ── */
QSplitter::handle {
    background-color: #E5E7EB;
    width: 1px;
}

/* ── Tool Tips ── */
QToolTip {
    background-color: #1F2937;
    color: #F9FAFB;
    border: none;
    padding: 6px 10px;
    font-size: 12px;
}

/* ── Dialog ── */
QDialog {
    background-color: #F7F8FA;
    color: #1A1D23;
}

/* ── Message Box ── */
QMessageBox {
    background-color: #FFFFFF;
}
QMessageBox QLabel {
    color: #374151;
    font-size: 13px;
}
"""

#  DATABASE HELPER

class DB:
    _conn = None

    @classmethod
    def conn(cls):
        if cls._conn is None or cls._conn.closed:
            cls._conn = psycopg2.connect(**DB_CONFIG)
            cls._conn.autocommit = False
        return cls._conn

    @classmethod
    def cursor(cls):
        return cls.conn().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    @classmethod
    def _ensure_clean(cls):
        try:
            conn = cls.conn()
            if conn.status == psycopg2.extensions.STATUS_IN_TRANSACTION:
                conn.rollback()
        except Exception:
            cls._conn = None

    @classmethod
    def execute(cls, sql, params=None, fetch=False):
        cls._ensure_clean()
        cur = cls.cursor()
        try:
            cur.execute(sql, params or ())
            if fetch:
                return cur.fetchall()
            cls.conn().commit()
            return cur.rowcount
        except Exception:
            cls.rollback()
            raise

    @classmethod
    def callproc(cls, proc, params):
        cls._ensure_clean()
        cur = cls.cursor()
        try:
            placeholders = ", ".join(["%s"] * len(params))
            cur.execute(f"CALL {proc}({placeholders})", params)
            cls.conn().commit()
        except Exception:
            cls.rollback()
            raise

    @classmethod
    def rollback(cls):
        if cls._conn and not cls._conn.closed:
            cls._conn.rollback()


#  UI HELPERS

def _fill_table(table_widget, rows, hidden_cols=None):
    hidden_cols = hidden_cols or []
    table_widget.setSortingEnabled(False)
    table_widget.setRowCount(0)
    for r, row in enumerate(rows):
        table_widget.insertRow(r)
        for c, val in enumerate(row.values()):
            item = QtWidgets.QTableWidgetItem(str(val) if val is not None else "")
            item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
            table_widget.setItem(r, c, item)
    for col in hidden_cols:
        table_widget.setColumnHidden(col, True)
    table_widget.setSortingEnabled(True)
    table_widget.horizontalHeader().setSectionResizeMode(
        QtWidgets.QHeaderView.ResizeToContents
    )
    table_widget.horizontalHeader().setStretchLastSection(True)


# Status color palette
STATUS_COLORS = {
    "Available":  ("#D1FAE5", "#065F46"),
    "Borrowed":   ("#FEF3C7", "#92400E"),
    "Overdue":    ("#FEE2E2", "#991B1B"),
    "For Repair": ("#EDE9FE", "#5B21B6"),
    "Defective":  ("#FEE2E2", "#991B1B"),
    "Disposed":   ("#F3F4F6", "#4B5563"),
    "Reserved":   ("#DBEAFE", "#1E40AF"),
    "Returned":   ("#D1FAE5", "#065F46"),
}


def _colorize_status_col(table_widget, col_index):
    for r in range(table_widget.rowCount()):
        item = table_widget.item(r, col_index)
        if item:
            status = item.text()
            bg, fg = STATUS_COLORS.get(status, ("#F3F4F6", "#374151"))
            item.setBackground(QtGui.QColor(bg))
            item.setForeground(QtGui.QColor(fg))
            font = item.font()
            font.setBold(True)
            item.setFont(font)


def _make_badge_widget(status):
    """Return a styled QLabel badge for status display."""
    lbl = QtWidgets.QLabel(status)
    bg, fg = STATUS_COLORS.get(status, ("#F3F4F6", "#374151"))
    lbl.setStyleSheet(
        f"background-color: {bg}; color: {fg}; font-size: 11px; font-weight: 600;"
        f"padding: 3px 9px;"
    )
    lbl.setAlignment(QtCore.Qt.AlignCenter)
    return lbl


def _section_label(text):
    lbl = QtWidgets.QLabel(text)
    lbl.setStyleSheet(
        "font-size: 11px; font-weight: 600; color: #6B7280;"
        "text-transform: uppercase; letter-spacing: 0.5px;"
    )
    return lbl


def _divider():
    line = QtWidgets.QFrame()
    line.setFrameShape(QtWidgets.QFrame.HLine)
    line.setStyleSheet("background-color: #E5E7EB; border: none; max-height: 1px;")
    return line


def _card_frame(parent=None):
    """White card with border and radius."""
    f = QtWidgets.QFrame(parent)
    f.setStyleSheet(
        "QFrame { background-color: #FFFFFF}"
    )
    return f


#  STAT CARD

class StatCard(QtWidgets.QFrame):
    def __init__(self, label, value="0", icon_color="#3B5BDB", parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1px solid #E5E7EB; }"
        )
        self.setFixedHeight(90)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        top_row = QtWidgets.QHBoxLayout()
        lbl = QtWidgets.QLabel(label)
        lbl.setStyleSheet("font-size: 12px; color: #6B7280; font-weight: 500;"
                          "border: none; background: transparent;")
        top_row.addWidget(lbl)
        top_row.addStretch()

        dot = QtWidgets.QLabel("●")
        dot.setStyleSheet(f"font-size: 8px; color: {icon_color};"
                          "border: none; background: transparent;")
        top_row.addWidget(dot)
        layout.addLayout(top_row)

        self.value_lbl = QtWidgets.QLabel(value)
        self.value_lbl.setStyleSheet(
            "font-size: 28px; font-weight: 700; color: #111827;"
            "border: none; background: transparent;"
        )
        layout.addWidget(self.value_lbl)

    def set_value(self, v):
        self.value_lbl.setText(str(v))


# TOOLBAR BUTTON

def _toolbar_btn(label, icon_text="", primary=False, danger=False):
    btn = QtWidgets.QPushButton(f"{icon_text}  {label}" if icon_text else label)
    if primary:
        btn.setStyleSheet(
            "QPushButton { background-color: #3B5BDB; color: #FFFFFF; border: none;"
            "padding: 9px 18px; font-size: 13px; font-weight: 500; min-height: 36px; }"
            "QPushButton:hover { background-color: #3451C7; }"
            "QPushButton:pressed { background-color: #2F4AB5; }"
        )
    elif danger:
        btn.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #DC2626; border: 1px solid #FECACA;"
            "padding: 9px 18px; font-size: 13px; font-weight: 500; min-height: 36px; }"
            "QPushButton:hover { background-color: #FEF2F2; }"
        )
    else:
        btn.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #374151; border: 1px solid #D1D5DB;"
            "7px; padding: 9px 18px; font-size: 13px; font-weight: 500; min-height: 36px; }"
            "QPushButton:hover { background-color: #F9FAFB; border-color: #9CA3AF; }"
            "QPushButton:pressed { background-color: #F3F4F6; }"
        )
    return btn


# MAIN WINDOW

class MainWindow(QtWidgets.QMainWindow):

    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.setStyleSheet(APP_STYLE)

        self._apply_modern_chrome()
        self._connect_signals()
        self._init_dates()
        self._load_all()

    #  CHROME / LAYOUT

    def _apply_modern_chrome(self):
        ui = self.ui
        self.setMinimumSize(1200, 720)
        self.setWindowTitle("Materials Inventory — IT Asset Management")

        # ── Toolbar: restyle buttons
        for btn, lbl, icon, primary, danger in [
            (ui.btnAddDevice,  "Add Device",        "+", True,  False),
            (ui.btnBorrow,     "Borrow",            "↗", False, False),
            (ui.btnReturn,     "Return",            "↩", False, False),
            (ui.btnExport,     "Export CSV",        "⬇", False, False),
        ]:
            text = f"{icon}  {lbl}"
            btn.setText(text)
            if primary:
                btn.setStyleSheet(
                    "QPushButton { background-color: #3B5BDB; color: #fff; border: none;"
                    "padding: 8px 16px; font-size: 13px; font-weight:500; }"
                    "QPushButton:hover { background-color: #3451C7; }"
                )
            else:
                btn.setStyleSheet(
                    "QPushButton { background-color: #fff; color: #374151;"
                    "border: 1px solid #D1D5DB; padding: 8px 16px;"
                    "font-size: 13px; font-weight: 500; }"
                    "QPushButton:hover { background-color: #F9FAFB; border-color: #9CA3AF; }"
                )

        # Search bar
        if hasattr(ui, 'lineSearch'):
            ui.lineSearch.setPlaceholderText("🔍  Search by asset tag, name, model…")
            ui.lineSearch.setMinimumWidth(260)
            ui.lineSearch.setStyleSheet(
                "QLineEdit { background-color: #FFFFFF; border: 1px solid #D1D5DB;"
                "padding: 8px 14px; font-size: 13px; color: #1A1D23; }"
                "QLineEdit:focus { border-color: #3B5BDB; }"
            )
        if hasattr(ui, 'btnSearch'):
            ui.btnSearch.setStyleSheet(
                "QPushButton { background-color: #3B5BDB; color: #fff; border: none;"
                "padding: 8px 16px; font-size: 13px; font-weight: 500; }"
                "QPushButton:hover { background-color: #3451C7; }"
            )

        # Navigation tree
        if hasattr(ui, 'treeNavigation'):
            ui.treeNavigation.setHeaderHidden(True)
            ui.treeNavigation.setIndentation(14)
            ui.treeNavigation.setFixedWidth(250)
            ui.treeNavigation.setFixedHeight(700)
            ui.treeNavigation.setFixedSize(250, 700)
            ui.treeNavigation.setStyleSheet(
                "QTreeWidget { background-color: #FFFFFF; border: 1px solid #E5E7EB;"
                "padding: 6px 4px; outline: none; }"
                "QTreeWidget::item { padding: 8px 10px; color: #374151; }"
                "QTreeWidget::item:selected { background-color: #EEF2FF; color: #3B5BDB;"
                "font-weight: 600; }"
                "QTreeWidget::item:hover:!selected { background-color: #F9FAFB; }"
            )

        # Tables — shared style
        table_style = (
            "QTableWidget { background-color: #FFFFFF; border: 1px solid #E5E7EB;"
            "gridline-color: transparent;"
            "alternate-background-color: #F9FAFB; selection-background-color: #EEF2FF;"
            "selection-color: #1A1D23; outline: none; }"
            "QTableWidget::item { padding: 11px 14px; border-bottom: 1px solid #F3F4F6; color: #374151; }"
            "QTableWidget::item:selected { background-color: #EEF2FF; }"
            "QHeaderView::section { background-color: #F9FAFB; color: #6B7280; font-weight: 600;"
            "font-size: 11px; padding: 10px 14px; border: none;"
            "border-bottom: 1px solid #E5E7EB; }"
            "QHeaderView { background-color: #F9FAFB;}"
            "QTableCornerButton::section { background-color: #F9FAFB; border: none; }"
        )
        for tbl in (
            getattr(ui, 'tableInventory', None),
            getattr(ui, 'tableBorrowRecords', None),
            getattr(ui, 'tableLogs', None),
        ):
            if tbl:
                tbl.setStyleSheet(table_style)
                tbl.setAlternatingRowColors(True)
                tbl.setShowGrid(False)
                tbl.verticalHeader().setVisible(False)
                tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
                tbl.horizontalHeader().setHighlightSections(False)
                tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
                tbl.verticalHeader().setDefaultSectionSize(46)

        # Form buttons
        for btn in (
            getattr(ui, 'btnSaveDevice', None),
            getattr(ui, 'btnSubmitBorrow', None),
        ):
            if btn:
                btn.setStyleSheet(
                    "QPushButton { background-color: #3B5BDB; color: #fff; border: none;"
                    "padding: 10px 24px; font-size: 13px; font-weight: 600;"
                    "min-height: 40px; }"
                    "QPushButton:hover { background-color: #3451C7; }"
                )

        for btn in (
            getattr(ui, 'btnClearDeviceForm', None),
            getattr(ui, 'btnClearBorrowForm', None),
        ):
            if btn:
                btn.setStyleSheet(
                    "QPushButton { background-color: #FFFFFF; color: #374151;"
                    "border: 1px solid #D1D5DB; padding: 10px 20px;"
                    "font-size: 13px; font-weight: 500; min-height: 40px; }"
                    "QPushButton:hover { background-color: #F9FAFB; border-color: #9CA3AF; }"
                )

        if hasattr(ui, 'btnMarkReturned'):
            ui.btnMarkReturned.setStyleSheet(
                "QPushButton { background-color: #059669; color: #fff; border: none;"
                "padding: 9px 18px; font-size: 13px; font-weight: 500; }"
                "QPushButton:hover { background-color: #047857; }"
            )
            ui.btnMarkReturned.setText("↩  Mark as Returned")

        # Filter combo
        if hasattr(ui, 'cmbFilterStatus'):
            ui.cmbFilterStatus.setStyleSheet(
                "QComboBox { background-color: #FFFFFF; border: 1px solid #D1D5DB;"
                "padding: 7px 12px; font-size: 13px; color: #374151; }"
                "QComboBox:focus { border-color: #3B5BDB; }"
                "QComboBox::drop-down { border: none; width: 24px; }"
                "QComboBox QAbstractItemView { background: #FFFFFF; border: 1px solid #E5E7EB;"
                "selection-background-color: #EEF2FF; }"
            )
        self._restyle_dashboard_cards()

    def _restyle_dashboard_cards(self):

        ui = self.ui
        card_meta = [
            ('lblCardNum',  "Total Devices",    "#000000"),
            ('lblCardNum1', "Available",        "#000000"),
            ('lblCardNum2', "Borrowed",         "#000000"),
            ('lblCardNum3', "Overdue",          "#000000"),
        ]
        for attr, label_text, color in card_meta:
            lbl = getattr(ui, attr, None)
            if lbl:
                lbl.setStyleSheet(
                    f"font-size: 32px; font-weight: 700; color: {color};"
                    "background: transparent; border: none;"
                )

    #  SIGNALS

    def _connect_signals(self):
        ui = self.ui
        ui.btnAddDevice.clicked.connect(lambda: ui.tabMain.setCurrentIndex(1))
        ui.btnBorrow.clicked.connect(lambda: ui.tabMain.setCurrentIndex(2))
        ui.btnReturn.clicked.connect(self._open_return_dialog)
        ui.btnExport.clicked.connect(self._export_inventory)
        ui.btnSearch.clicked.connect(self._search)
        ui.lineSearch.returnPressed.connect(self._search)

        ui.btnSaveDevice.clicked.connect(self._save_device)
        ui.btnClearDeviceForm.clicked.connect(self._clear_device_form)

        ui.btnSubmitBorrow.clicked.connect(self._submit_borrow)
        ui.btnClearBorrowForm.clicked.connect(self._clear_borrow_form)

        ui.btnMarkReturned.clicked.connect(self._mark_returned)
        ui.cmbFilterStatus.currentIndexChanged.connect(self._load_borrow_records)

        ui.treeNavigation.itemClicked.connect(self._nav_clicked)

        ui.actionAddDevice.triggered.connect(lambda: ui.tabMain.setCurrentIndex(1))
        ui.actionEditDevice.triggered.connect(self._edit_selected_device)
        ui.actionDeleteDevice.triggered.connect(self._delete_selected_device)
        ui.actionNewBorrow.triggered.connect(lambda: ui.tabMain.setCurrentIndex(2))
        ui.actionReturnDevice.triggered.connect(self._open_return_dialog)
        ui.actionBorrowHistory.triggered.connect(lambda: ui.tabMain.setCurrentIndex(3))
        ui.actionExportInventory.triggered.connect(self._export_inventory)
        ui.actionBackupDB.triggered.connect(self._backup_db)
        ui.actionExit.triggered.connect(self.close)
        ui.actionDeviceReport.triggered.connect(self._report_devices)
        ui.actionBorrowReport.triggered.connect(self._report_borrow)
        ui.actionOverdueReport.triggered.connect(self._report_overdue)
        ui.actionAbout.triggered.connect(self._show_about)

    def _init_dates(self):
        today = QtCore.QDate.currentDate()
        self.ui.dateDateAcquired.setDate(today)
        self.ui.dateBorrowed.setDate(today)
        self.ui.dateExpectedReturn.setDate(today.addDays(7))

    #  DATA LOADERS

    def _load_all(self):
        self._load_dashboard()
        self._load_inventory()
        self._populate_device_combo()
        self._load_borrow_records()
        self._load_audit_logs()

    def _load_dashboard(self):
        try:
            rows = DB.execute(
                "SELECT total_devices, available, borrowed, overdue "
                "FROM vw_dashboard_counts", fetch=True
            )
            if rows:
                r = rows[0]
                self.ui.lblCardNum.setText(str(r["total_devices"]))
                self.ui.lblCardNum1.setText(str(r["available"]))
                self.ui.lblCardNum2.setText(str(r["borrowed"]))
                self.ui.lblCardNum3.setText(str(r["overdue"]))
        except Exception as e:
            self._status(f"Dashboard error: {e}")

    def _load_inventory(self, search=None, classification=None):
        sql = """
            SELECT d.asset_tag        AS "Asset Tag",
                   d.device_name      AS "Device Name",
                   ct.name            AS "Classification",
                   d.brand_model      AS "Brand / Model",
                   d.serial_number    AS "Serial No.",
                   d.purpose          AS "Purpose",
                   d.designation      AS "Designation",
                   d.physical_location AS "Location",
                   d.status           AS "Status",
                   TO_CHAR(d.date_acquired,'YYYY-MM-DD') AS "Date Acquired",
                   cnd.name           AS "Condition"
            FROM devices d
            JOIN classification_types ct  ON ct.id = d.classification_id
            JOIN condition_types      cnd ON cnd.id = d.condition_id
        """
        params, conditions = [], []
        if search:
            conditions.append(
                "(LOWER(d.asset_tag) LIKE %s OR LOWER(d.device_name) LIKE %s "
                "OR LOWER(ct.name) LIKE %s OR LOWER(d.brand_model) LIKE %s)"
            )
            like = f"%{search.lower()}%"
            params += [like, like, like, like]
        if classification and classification != "All Devices":
            conditions.append("ct.name = %s")
            params.append(classification)
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY d.asset_tag"

        try:
            rows = DB.execute(sql, params, fetch=True)
            _fill_table(self.ui.tableInventory, rows)
            _colorize_status_col(self.ui.tableInventory, 8)
            self._status(f"{len(rows)} device(s) loaded.")
        except Exception as e:
            self._status(f"Load inventory error: {e}")

    def _load_borrow_records(self):
        status_map = {0: None, 1: "Borrowed", 2: "Returned", 3: "Overdue"}
        status_filter = status_map.get(self.ui.cmbFilterStatus.currentIndex())
        sql = """
            SELECT br.id                                        AS "Txn ID",
                   d.device_name                               AS "Device Name",
                   d.asset_tag                                 AS "Asset Tag",
                   br.borrower_name                            AS "Borrower Name",
                   br.borrower_designation                     AS "Designation",
                   dep.name                                    AS "Department",
                   TO_CHAR(br.date_borrowed,'YYYY-MM-DD')      AS "Date Borrowed",
                   TO_CHAR(br.expected_return_date,'YYYY-MM-DD') AS "Expected Return",
                   TO_CHAR(br.actual_return_date,'YYYY-MM-DD') AS "Date Returned",
                   br.borrow_purpose                           AS "Purpose",
                   br.use_location                             AS "Location Used",
                   br.status                                   AS "Status"
            FROM borrow_records br
            JOIN devices     d   ON d.id   = br.device_id
            JOIN departments dep ON dep.id = br.department_id
        """
        params = []
        if status_filter:
            sql += " WHERE br.status = %s"
            params.append(status_filter)
        sql += " ORDER BY br.id DESC"
        try:
            rows = DB.execute(sql, params, fetch=True)
            _fill_table(self.ui.tableBorrowRecords, rows)
            _colorize_status_col(self.ui.tableBorrowRecords, 11)
        except Exception as e:
            self._status(f"Load borrow records error: {e}")

    def _load_audit_logs(self):
        HEADERS = ["Log ID", "Timestamp", "Action", "Module",
                   "Asset Tag", "Performed By", "Details"]
        sql = """
            SELECT id                                              AS "Log ID",
                   TO_CHAR(created_at,'YYYY-MM-DD HH24:MI:SS')   AS "Timestamp",
                   action                                         AS "Action",
                   module                                         AS "Module",
                   COALESCE(asset_tag,'—')                        AS "Asset Tag",
                   performed_by                                   AS "Performed By",
                   details                                        AS "Details"
            FROM audit_logs
            ORDER BY id DESC
            LIMIT 500
        """
        try:
            rows = DB.execute(sql, fetch=True)

            tbl = self.ui.tableLogs
            tbl.setColumnCount(len(HEADERS))
            tbl.setHorizontalHeaderLabels(HEADERS)

            _fill_table(tbl, rows)
            self._status(f"{len(rows)} audit log(s) loaded.")
        except Exception as e:
            # Temporarily make errors visible while debugging
            self._warn(f"Audit log error: {e}")
            self._status(f"Load logs error: {e}")

    def _populate_device_combo(self):
        try:
            rows = DB.execute(
                "SELECT asset_tag, device_name FROM devices "
                "WHERE status = 'Available' ORDER BY asset_tag",
                fetch=True
            )
            cmb = self.ui.cmbSelectDevice
            cmb.clear()
            cmb.addItem("— Select available device —")
            for r in rows:
                cmb.addItem(f"{r['asset_tag']} — {r['device_name']}", r['asset_tag'])
        except Exception as e:
            self._status(f"Device combo error: {e}")

    #  ADD / EDIT / DELETE DEVICE

    def _save_device(self):
        ui = self.ui
        asset_tag   = ui.inputAssetTag.text().strip()
        device_name = ui.inputDeviceName.text().strip()
        classif     = ui.cmbClassification.currentText()
        brand       = ui.inputBrand.text().strip()
        serial      = ui.inputSerial.text().strip()
        condition   = ui.cmbCondition.currentText()
        purpose     = ui.inputPurpose.text().strip()
        designation = ui.inputDesignation.text().strip()
        location    = ui.inputLocation.text().strip()
        date_acq    = ui.dateDateAcquired.date().toString("yyyy-MM-dd")
        supplier    = ui.inputSupplier.text().strip()
        cost_txt    = ui.inputCost.text().strip() or "0"
        remarks     = ui.inputRemarks.toPlainText().strip()

        if not asset_tag:
            return self._warn("Asset Tag / ID is required.")
        if not device_name:
            return self._warn("Device Name is required.")
        if classif == "-- Select Type --":
            return self._warn("Please select a Classification.")
        if not designation:
            return self._warn("Designation / Dept is required.")
        try:
            cost = float(cost_txt.replace(",", ""))
        except ValueError:
            return self._warn("Acquisition Cost must be a number.")

        try:
            DB.execute("""
                INSERT INTO devices
                    (asset_tag, device_name, classification_id, brand_model,
                     serial_number, purpose, designation, physical_location,
                     date_acquired, supplier, acquisition_cost, condition_id, status)
                VALUES (
                    %s, %s,
                    (SELECT id FROM classification_types WHERE name = %s),
                    %s, %s, %s, %s, %s, %s, %s, %s,
                    (SELECT id FROM condition_types WHERE name = %s),
                    'Available'
                )
            """, (asset_tag, device_name, classif, brand, serial,
                  purpose, designation, location, date_acq, supplier, cost, condition))
            DB.execute("""
                INSERT INTO audit_logs (action, module, asset_tag, performed_by, details)
                VALUES ('ADD_DEVICE','Inventory',%s,%s,%s)
            """, (asset_tag, PERFORMED_BY,
                  f"Added device '{device_name}' ({classif})."))
            self._info(f"Device '{asset_tag}' added to inventory.")
            self._clear_device_form()
            self._load_all()
            ui.tabMain.setCurrentIndex(0)
        except psycopg2.errors.UniqueViolation:
            DB.rollback()
            self._warn(f"Asset Tag '{asset_tag}' already exists.")
        except Exception as e:
            DB.rollback()
            self._warn(f"Save failed: {e}")

    def _clear_device_form(self):
        ui = self.ui
        for w in (ui.inputAssetTag, ui.inputDeviceName, ui.inputBrand,
                  ui.inputSerial, ui.inputPurpose, ui.inputDesignation,
                  ui.inputLocation, ui.inputSupplier, ui.inputCost):
            w.clear()
        ui.inputRemarks.clear()
        ui.cmbClassification.setCurrentIndex(0)
        ui.cmbCondition.setCurrentIndex(0)
        ui.dateDateAcquired.setDate(QtCore.QDate.currentDate())

    def _edit_selected_device(self):
        row = self.ui.tableInventory.currentRow()
        if row < 0:
            return self._warn("Select a device in the inventory table first.")
        asset_tag = self.ui.tableInventory.item(row, 0).text()
        try:
            rows = DB.execute("""
                SELECT d.*, ct.name AS classif_name, cnd.name AS cond_name
                FROM devices d
                JOIN classification_types ct ON ct.id = d.classification_id
                JOIN condition_types cnd ON cnd.id = d.condition_id
                WHERE d.asset_tag = %s
            """, (asset_tag,), fetch=True)
        except Exception as e:
            return self._warn(str(e))
        if not rows:
            return self._warn("Device not found.")
        d, ui = rows[0], self.ui
        ui.inputAssetTag.setText(d["asset_tag"])
        ui.inputDeviceName.setText(d["device_name"])
        idx = ui.cmbClassification.findText(d["classif_name"])
        if idx >= 0:
            ui.cmbClassification.setCurrentIndex(idx)
        ui.inputBrand.setText(d["brand_model"] or "")
        ui.inputSerial.setText(d["serial_number"] or "")
        idx = ui.cmbCondition.findText(d["cond_name"])
        if idx >= 0:
            ui.cmbCondition.setCurrentIndex(idx)
        ui.inputPurpose.setText(d["purpose"] or "")
        ui.inputDesignation.setText(d["designation"] or "")
        ui.inputLocation.setText(d["physical_location"] or "")
        if d["date_acquired"]:
            ui.dateDateAcquired.setDate(
                QtCore.QDate.fromString(str(d["date_acquired"]), "yyyy-MM-dd"))
        ui.inputSupplier.setText(d["supplier"] or "")
        ui.inputCost.setText(str(d["acquisition_cost"] or "0.00"))
        ui.inputRemarks.setPlainText(d["remarks"] or "")
        try:
            ui.btnSaveDevice.clicked.disconnect()
        except TypeError:
            pass
        ui.btnSaveDevice.setText("Update Device")
        ui.btnSaveDevice.clicked.connect(lambda: self._update_device(asset_tag))
        ui.tabMain.setCurrentIndex(1)

    def _update_device(self, original_asset_tag):
        ui = self.ui
        try:
            DB.execute("""
                UPDATE devices SET
                    asset_tag          = %s,
                    device_name        = %s,
                    classification_id  = (SELECT id FROM classification_types WHERE name = %s),
                    brand_model        = %s,
                    serial_number      = %s,
                    purpose            = %s,
                    designation        = %s,
                    physical_location  = %s,
                    date_acquired      = %s,
                    supplier           = %s,
                    acquisition_cost   = %s,
                    condition_id       = (SELECT id FROM condition_types WHERE name = %s),
                    remarks            = %s
                WHERE asset_tag = %s
            """, (
                ui.inputAssetTag.text().strip(),
                ui.inputDeviceName.text().strip(),
                ui.cmbClassification.currentText(),
                ui.inputBrand.text().strip(),
                ui.inputSerial.text().strip(),
                ui.inputPurpose.text().strip(),
                ui.inputDesignation.text().strip(),
                ui.inputLocation.text().strip(),
                ui.dateDateAcquired.date().toString("yyyy-MM-dd"),
                ui.inputSupplier.text().strip(),
                float(ui.inputCost.text().strip().replace(",", "") or "0"),
                ui.cmbCondition.currentText(),
                ui.inputRemarks.toPlainText().strip(),
                original_asset_tag,
            ))
            DB.execute("""
                INSERT INTO audit_logs (action, module, asset_tag, performed_by, details)
                VALUES ('EDIT_DEVICE','Inventory',%s,%s,'Device record updated.')
            """, (original_asset_tag, PERFORMED_BY))
            self._info("Device updated successfully.")
            self._reset_save_button()
            self._clear_device_form()
            self._load_all()
            ui.tabMain.setCurrentIndex(0)
        except Exception as e:
            DB.rollback()
            self._warn(f"Update failed: {e}")

    def _reset_save_button(self):
        try:
            self.ui.btnSaveDevice.clicked.disconnect()
        except TypeError:
            pass
        self.ui.btnSaveDevice.setText("Save to Inventory")
        self.ui.btnSaveDevice.clicked.connect(self._save_device)

    def _delete_selected_device(self):
        row = self.ui.tableInventory.currentRow()
        if row < 0:
            return self._warn("Select a device in the inventory table first.")
        asset_tag = self.ui.tableInventory.item(row, 0).text()
        status    = self.ui.tableInventory.item(row, 8).text()
        if status == "Borrowed":
            return self._warn("Cannot delete a device that is currently borrowed.")
        reply = QtWidgets.QMessageBox.question(
            self, "Confirm Delete",
            f"Permanently delete device '{asset_tag}'?\nThis cannot be undone.",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return
        try:
            DB.execute("DELETE FROM devices WHERE asset_tag = %s", (asset_tag,))
            DB.execute("""
                INSERT INTO audit_logs (action, module, asset_tag, performed_by, details)
                VALUES ('DELETE_DEVICE','Inventory',%s,%s,'Device deleted.')
            """, (asset_tag, PERFORMED_BY))
            self._info(f"Device '{asset_tag}' deleted.")
            self._load_all()
        except Exception as e:
            DB.rollback()
            self._warn(f"Delete failed: {e}")

    # BORROW

    def _submit_borrow(self):
        ui = self.ui
        borrower_name  = ui.inputBorrowerName.text().strip()
        borrower_desig = ui.inputBorrowerDesig.text().strip()
        dept           = ui.cmbBorrowerDept.currentText()
        contact        = ui.inputBorrowerContact.text().strip()
        date_borr      = ui.dateBorrowed.date().toString("yyyy-MM-dd")
        date_ret       = ui.dateExpectedReturn.date().toString("yyyy-MM-dd")
        purpose        = ui.inputBorrowPurpose.toPlainText().strip()
        use_loc        = ui.inputUseLocation.text().strip()
        cmb_idx        = ui.cmbSelectDevice.currentIndex()
        asset_tag      = ui.cmbSelectDevice.itemData(cmb_idx)

        if not borrower_name:
            return self._warn("Borrower full name is required.")
        if not borrower_desig:
            return self._warn("Borrower designation is required.")
        if dept == "-- Select Department --":
            return self._warn("Please select a department.")
        if not asset_tag:
            return self._warn("Please select an available device.")
        if not purpose:
            return self._warn("Borrow purpose is required.")
        if not use_loc:
            return self._warn("'Where to be Used' is required.")

        try:
            DB.callproc("sp_submit_borrow", (
                asset_tag, borrower_name, borrower_desig, dept,
                contact or None, date_borr, date_ret or None,
                purpose, use_loc, PERFORMED_BY
            ))
            self._info(f"Borrow request submitted for '{asset_tag}'.")
            self._clear_borrow_form()
            self._load_all()
            ui.tabMain.setCurrentIndex(3)
        except Exception as e:
            DB.rollback()
            self._warn(f"Borrow submission failed: {e}")

    def _clear_borrow_form(self):
        ui = self.ui
        for w in (ui.inputBorrowerName, ui.inputBorrowerDesig,
                  ui.inputBorrowerContact, ui.inputUseLocation):
            w.clear()
        ui.inputBorrowPurpose.clear()
        ui.cmbBorrowerDept.setCurrentIndex(0)
        ui.cmbSelectDevice.setCurrentIndex(0)
        today = QtCore.QDate.currentDate()
        ui.dateBorrowed.setDate(today)
        ui.dateExpectedReturn.setDate(today.addDays(7))

    #  RETURN DIALOG

    def _open_return_dialog(self):
        try:
            records = DB.execute("""
                SELECT br.id                                         AS txn_id,
                       d.asset_tag                                   AS asset_tag,
                       d.device_name                                 AS device_name,
                       br.borrower_name                              AS borrower_name,
                       br.borrower_designation                       AS designation,
                       dep.name                                      AS department,
                       TO_CHAR(br.date_borrowed,'YYYY-MM-DD')        AS date_borrowed,
                       TO_CHAR(br.expected_return_date,'YYYY-MM-DD') AS expected_return,
                       br.status                                     AS status,
                       cnd.name                                      AS condition
                FROM borrow_records br
                JOIN devices          d   ON d.id   = br.device_id
                JOIN departments      dep ON dep.id = br.department_id
                JOIN condition_types  cnd ON cnd.id = d.condition_id
                WHERE br.status IN ('Borrowed','Overdue')
                ORDER BY br.status DESC, br.expected_return_date
            """, fetch=True)
        except Exception as e:
            return self._warn(f"Could not load borrow records: {e}")
        if not records:
            return self._warn("No currently borrowed devices to return.")

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Return Device")
        dlg.setMinimumSize(980, 600)
        dlg.setStyleSheet(
            "QDialog { background-color: #F7F8FA; }"
            "QLabel { background: transparent; }"
        )

        layout = QtWidgets.QVBoxLayout(dlg)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 20)

        # Header
        hdr = QtWidgets.QLabel("Return Borrowed Device")
        hdr.setStyleSheet("font-size: 17px; font-weight: 700; color: #111827;")
        layout.addWidget(hdr)

        hint = QtWidgets.QLabel(
            "Select a transaction, update the return condition if needed, then confirm.")
        hint.setStyleSheet("font-size: 12px; color: #6B7280;")
        layout.addWidget(hint)
        layout.addWidget(_divider())

        # Borrowed records table
        cols = ["Txn #", "Asset Tag", "Device Name", "Borrower",
                "Designation", "Department", "Borrowed", "Expected Return", "Status"]
        tbl = QtWidgets.QTableWidget(len(records), len(cols))
        tbl.setHorizontalHeaderLabels(cols)
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        tbl.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        tbl.setAlternatingRowColors(True)
        tbl.setShowGrid(False)
        tbl.verticalHeader().setVisible(False)
        tbl.horizontalHeader().setHighlightSections(False)
        tbl.setStyleSheet(
            "QTableWidget { background:#FFFFFF; border: 1px solid #E5E7EB;"
            "alternate-background-color: #F9FAFB;"
            "selection-background-color: #EEF2FF; outline: none; }"
            "QTableWidget::item { padding: 10px 12px; border-bottom: 1px solid #F3F4F6; color: #374151; }"
            "QTableWidget::item:selected { background-color: #EEF2FF; color: #1A1D23; }"
            "QHeaderView::section { background-color: #F9FAFB; color: #6B7280; font-weight: 600;"
            "font-size: 11px; padding: 10px 12px; border: none; border-bottom: 1px solid #E5E7EB; }"
        )
        tbl.verticalHeader().setDefaultSectionSize(44)

        for r, rec in enumerate(records):
            values = [
                str(rec["txn_id"]), rec["asset_tag"], rec["device_name"],
                rec["borrower_name"], rec["designation"], rec["department"],
                rec["date_borrowed"] or "", rec["expected_return"] or "",
                rec["status"],
            ]
            for c, val in enumerate(values):
                item = QtWidgets.QTableWidgetItem(val)
                item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
                if c == 8:  # status col
                    bg, fg = STATUS_COLORS.get(val, ("#F3F4F6", "#374151"))
                    item.setBackground(QtGui.QColor(bg))
                    item.setForeground(QtGui.QColor(fg))
                    f = item.font(); f.setBold(True); item.setFont(f)
                tbl.setItem(r, c, item)

        tbl.resizeColumnsToContents()
        tbl.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(tbl)

        # Detail panel
        detail_frame = _card_frame()
        detail_frame.setVisible(False)
        d_layout = QtWidgets.QVBoxLayout(detail_frame)
        d_layout.setContentsMargins(18, 14, 18, 14)
        d_layout.setSpacing(12)

        det_title = QtWidgets.QLabel("Return Details")
        det_title.setStyleSheet("font-size: 14px; font-weight: 600; color: #111827;")
        d_layout.addWidget(det_title)
        d_layout.addWidget(_divider())

        content_row = QtWidgets.QHBoxLayout()
        content_row.setSpacing(24)

        # Left: summary
        lbl_summary = QtWidgets.QLabel()
        lbl_summary.setStyleSheet("font-size: 13px; color: #374151; line-height: 1.6;")
        lbl_summary.setWordWrap(True)
        content_row.addWidget(lbl_summary, 2)

        # Right: editable fields
        right = QtWidgets.QVBoxLayout()
        right.setSpacing(10)

        # Return date row
        r_date = QtWidgets.QHBoxLayout()
        lbl_rd = QtWidgets.QLabel("Return date")
        lbl_rd.setStyleSheet("font-size: 12px; font-weight: 500; color: #6B7280; min-width: 110px;")
        date_returned = QtWidgets.QDateEdit()
        date_returned.setCalendarPopup(True)
        date_returned.setDate(QtCore.QDate.currentDate())
        date_returned.setDisplayFormat("yyyy-MM-dd")
        date_returned.setStyleSheet(
            "QDateEdit { background: #FFFFFF; border: 1px solid #D1D5DB;"
            "padding: 7px 12px; font-size: 13px; }"
            "QDateEdit:focus { border-color: #3B5BDB; }"
        )
        r_date.addWidget(lbl_rd)
        r_date.addWidget(date_returned)
        right.addLayout(r_date)

        # Condition row
        r_cond = QtWidgets.QHBoxLayout()
        lbl_cnd = QtWidgets.QLabel("Device condition")
        lbl_cnd.setStyleSheet("font-size: 12px; font-weight: 500; color: #6B7280; min-width: 110px;")
        cmb_condition = QtWidgets.QComboBox()
        cmb_condition.addItems(["New", "Good", "Fair", "For Repair", "Defective"])
        cmb_condition.setStyleSheet(
            "QComboBox { background: #FFFFFF; border: 1px solid #D1D5DB;"
            "padding: 7px 12px; font-size: 13px; }"
            "QComboBox QAbstractItemView { background: #FFFFFF; border: 1px solid #E5E7EB;"
            "selection-background-color: #EEF2FF; }"
        )
        r_cond.addWidget(lbl_cnd)
        r_cond.addWidget(cmb_condition)
        right.addLayout(r_cond)

        # Notes row
        r_notes = QtWidgets.QHBoxLayout()
        lbl_nt = QtWidgets.QLabel("Notes")
        lbl_nt.setStyleSheet("font-size: 12px; font-weight: 500; color: #6B7280; min-width: 110px;")
        lbl_nt.setAlignment(QtCore.Qt.AlignTop)
        txt_notes = QtWidgets.QTextEdit()
        txt_notes.setPlaceholderText("Optional — describe condition, accessories, etc.")
        txt_notes.setFixedHeight(64)
        txt_notes.setStyleSheet(
            "QTextEdit { background: #FFFFFF; border: 1px solid #D1D5DB;"
            "padding: 7px 10px; font-size: 13px; }"
            "QTextEdit:focus { border-color: #3B5BDB; }"
        )
        r_notes.addWidget(lbl_nt)
        r_notes.addWidget(txt_notes)
        right.addLayout(r_notes)

        content_row.addLayout(right, 3)
        d_layout.addLayout(content_row)
        layout.addWidget(detail_frame)

        # Button bar
        btn_bar = QtWidgets.QHBoxLayout()
        btn_bar.addStretch()

        btn_cancel = QtWidgets.QPushButton("Cancel")
        btn_cancel.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #374151; border: 1px solid #D1D5DB;"
            "padding: 9px 20px; font-size: 13px; font-weight: 500; }"
            "QPushButton:hover { background: #F9FAFB; border-color: #9CA3AF; }"
        )
        btn_confirm = QtWidgets.QPushButton("✔  Confirm Return")
        btn_confirm.setEnabled(False)
        btn_confirm.setStyleSheet(
            "QPushButton { background: #059669; color: #fff; border: none;"
            "padding: 9px 22px; font-size: 13px; font-weight: 600; }"
            "QPushButton:hover { background: #047857; }"
            "QPushButton:disabled { background: #D1D5DB; color: #9CA3AF; }"
        )
        btn_bar.addWidget(btn_cancel)
        btn_bar.addSpacing(8)
        btn_bar.addWidget(btn_confirm)
        layout.addLayout(btn_bar)

        # State
        selected_txn_id    = [None]
        selected_asset_tag = [None]
        selected_condition = [None]

        def on_row_selected():
            if not tbl.selectedItems():
                detail_frame.setVisible(False)
                btn_confirm.setEnabled(False)
                return
            r_idx = tbl.currentRow()
            rec = records[r_idx]
            selected_txn_id[0]    = rec["txn_id"]
            selected_asset_tag[0] = rec["asset_tag"]
            selected_condition[0] = rec["condition"]
            idx = cmb_condition.findText(rec["condition"])
            if idx >= 0:
                cmb_condition.setCurrentIndex(idx)
            overdue_html = ""
            if rec["status"] == "Overdue":
                overdue_html = (
                    f'<br><span style="color:#DC2626;font-weight:600;">'
                    f'⚠ Overdue — expected {rec["expected_return"]}</span>'
                )
            lbl_summary.setText(
                f"<b>Txn #:</b> {rec['txn_id']}<br>"
                f"<b>Device:</b> {rec['device_name']} ({rec['asset_tag']})<br>"
                f"<b>Borrower:</b> {rec['borrower_name']}<br>"
                f"<b>Dept:</b> {rec['department']} — {rec['designation']}<br>"
                f"<b>Borrowed:</b> {rec['date_borrowed']}<br>"
                f"<b>Expected return:</b> {rec['expected_return'] or '—'}"
                f"{overdue_html}"
            )
            detail_frame.setVisible(True)
            btn_confirm.setEnabled(True)

        tbl.itemSelectionChanged.connect(on_row_selected)

        def on_confirm():
            txn_id    = selected_txn_id[0]
            asset_tag = selected_asset_tag[0]
            new_cond  = cmb_condition.currentText()
            notes     = txt_notes.toPlainText().strip()
            ret_date  = date_returned.date().toString("yyyy-MM-dd")
            if txn_id is None:
                return
            reply = QtWidgets.QMessageBox.question(
                dlg, "Confirm Return",
                f"Mark Transaction #{txn_id} ({asset_tag}) as Returned?\n\n"
                f"Return Date  : {ret_date}\n"
                f"Condition    : {new_cond}"
                + (f"\nNotes        : {notes}" if notes else ""),
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
            )
            if reply != QtWidgets.QMessageBox.Yes:
                return
            try:
                DB.callproc("sp_mark_returned", (txn_id, PERFORMED_BY))
                DB.execute(
                    "UPDATE borrow_records SET actual_return_date = %s WHERE id = %s",
                    (ret_date, txn_id)
                )
                if new_cond != selected_condition[0]:
                    DB.execute(
                        "UPDATE devices SET condition_id = "
                        "(SELECT id FROM condition_types WHERE name = %s) "
                        "WHERE asset_tag = %s",
                        (new_cond, asset_tag)
                    )
                if notes:
                    DB.execute("""
                        INSERT INTO audit_logs
                            (action, module, asset_tag, performed_by, details)
                        VALUES ('RETURN_NOTE','Borrowing',%s,%s,%s)
                    """, (asset_tag, PERFORMED_BY,
                          f"Return note for Txn #{txn_id}: {notes}"))
                dlg.accept()
                self._load_all()
                QtWidgets.QMessageBox.information(
                    self, "Returned",
                    f"Transaction #{txn_id} — {asset_tag} marked as Returned.\n"
                    f"Condition recorded: {new_cond}."
                )
            except Exception as e:
                DB.rollback()
                self._warn(f"Return failed: {e}")

        btn_confirm.clicked.connect(on_confirm)
        btn_cancel.clicked.connect(dlg.reject)
        dlg.exec_()

    def _mark_returned(self):
        row = self.ui.tableBorrowRecords.currentRow()
        if row < 0:
            self._open_return_dialog()
            return
        status_item = self.ui.tableBorrowRecords.item(row, 11)
        if status_item and status_item.text() == "Returned":
            return self._warn("This record is already marked as Returned.")
        self._open_return_dialog()

    # SEARCH

    def _search(self):
        term = self.ui.lineSearch.text().strip()
        if not term:
            self._load_inventory()
            return
        self._load_inventory(search=term)
        sql = """
            SELECT br.id AS "Txn ID", d.device_name AS "Device Name",
                   d.asset_tag AS "Asset Tag", br.borrower_name AS "Borrower Name",
                   br.borrower_designation AS "Designation", dep.name AS "Department",
                   TO_CHAR(br.date_borrowed,'YYYY-MM-DD') AS "Date Borrowed",
                   TO_CHAR(br.expected_return_date,'YYYY-MM-DD') AS "Expected Return",
                   TO_CHAR(br.actual_return_date,'YYYY-MM-DD') AS "Date Returned",
                   br.borrow_purpose AS "Purpose", br.use_location AS "Location Used",
                   br.status AS "Status"
            FROM borrow_records br
            JOIN devices d ON d.id = br.device_id
            JOIN departments dep ON dep.id = br.department_id
            WHERE LOWER(br.borrower_name) LIKE %s
               OR LOWER(d.asset_tag) LIKE %s
               OR LOWER(d.device_name) LIKE %s
            ORDER BY br.id DESC
        """
        like = f"%{term.lower()}%"
        try:
            rows = DB.execute(sql, (like, like, like), fetch=True)
            _fill_table(self.ui.tableBorrowRecords, rows)
            _colorize_status_col(self.ui.tableBorrowRecords, 11)
        except Exception as e:
            self._status(f"Search error: {e}")

    #  NAVIGATION

    def _nav_clicked(self, item, _col):
        text = item.text(0)
        ui   = self.ui
        category_map = {
            "PC Units":            "PC Unit",
            "POS Printers":        "POS Printer",
            "Dot Matrix Printers": "Dot Matrix Printer",
            "Network Devices":     "Network Switch",
            "Mobile / Tablets":    "Mobile / Tablet",
            "Peripherals":         "Monitor",
            "Other Equipment":     "Other",
        }
        if text == "All Devices":
            self._load_inventory()
            ui.tabMain.setCurrentIndex(0)
        elif text in category_map:
            self._load_inventory(classification=category_map[text])
            ui.tabMain.setCurrentIndex(0)
        elif text == "Currently Borrowed":
            ui.cmbFilterStatus.setCurrentIndex(1)
            ui.tabMain.setCurrentIndex(3)
        elif text == "Returned":
            ui.cmbFilterStatus.setCurrentIndex(2)
            ui.tabMain.setCurrentIndex(3)
        elif text == "Overdue":
            ui.cmbFilterStatus.setCurrentIndex(3)
            ui.tabMain.setCurrentIndex(3)
        elif text == "Device Summary":
            ui.tabMain.setCurrentIndex(4)
            self._report_devices()

        elif text == "Borrow History":
            ui.tabMain.setCurrentIndex(3)
            self._load_borrow_records()

        elif text == "Audit Logs":
            ui.tabMain.setCurrentIndex(4)
            self._load_audit_logs()
        elif text == "Settings":
            self._show_settings()

    # EXPORT

    def _export_inventory(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Export Inventory", "inventory_export.csv",
            "CSV Files (*.csv);;All Files (*)"
        )
        if not path:
            return
        try:
            rows = DB.execute("""
                SELECT d.asset_tag, d.device_name, ct.name AS classification,
                       d.brand_model, d.serial_number, d.purpose, d.designation,
                       d.physical_location, d.status,
                       TO_CHAR(d.date_acquired,'YYYY-MM-DD') AS date_acquired,
                       cnd.name AS condition, d.supplier, d.acquisition_cost, d.remarks
                FROM devices d
                JOIN classification_types ct  ON ct.id = d.classification_id
                JOIN condition_types      cnd ON cnd.id = d.condition_id
                ORDER BY d.asset_tag
            """, fetch=True)
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
            self._info(f"Exported {len(rows)} records to {path}")
        except Exception as e:
            self._warn(f"Export failed: {e}")

    def _backup_db(self):
        ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Backup Database", f"backup_{ts}.sql", "SQL Files (*.sql)"
        )
        if not path:
            return
        cmd = (
            f'pg_dump -h {DB_CONFIG["host"]} -p {DB_CONFIG["port"]} '
            f'-U {DB_CONFIG["user"]} -d {DB_CONFIG["dbname"]} -f "{path}"'
        )
        ret = os.system(cmd)
        if ret == 0:
            self._info(f"Database backed up to {path}")
        else:
            self._warn("Backup failed. Make sure pg_dump is on your PATH.")

    #  REPORTS

    def _report_devices(self):
        try:
            rows = DB.execute("""
                SELECT ct.name AS "Classification", COUNT(*) AS "Count",
                       SUM(CASE WHEN d.status='Available' THEN 1 ELSE 0 END) AS "Available",
                       SUM(CASE WHEN d.status='Borrowed'  THEN 1 ELSE 0 END) AS "Borrowed",
                       ROUND(SUM(d.acquisition_cost),2) AS "Total Cost (PHP)"
                FROM devices d
                JOIN classification_types ct ON ct.id = d.classification_id
                GROUP BY ct.name, ct.display_order
                ORDER BY ct.display_order
            """, fetch=True)
            self._show_report_dialog("Device Summary Report", rows)
        except Exception as e:
            self._warn(str(e))

    def _report_borrow(self):
        try:
            rows = DB.execute("""
                SELECT dep.name AS "Department",
                       COUNT(*) AS "Total Borrows",
                       SUM(CASE WHEN br.status='Borrowed'  THEN 1 ELSE 0 END) AS "Active",
                       SUM(CASE WHEN br.status='Returned'  THEN 1 ELSE 0 END) AS "Returned",
                       SUM(CASE WHEN br.status='Overdue'   THEN 1 ELSE 0 END) AS "Overdue"
                FROM borrow_records br
                JOIN departments dep ON dep.id = br.department_id
                GROUP BY dep.name, dep.display_order
                ORDER BY dep.display_order
            """, fetch=True)
            self._show_report_dialog("Borrow Report by Department", rows)
        except Exception as e:
            self._warn(str(e))

    def _report_overdue(self):
        try:
            rows = DB.execute("""
                SELECT br.id AS "Txn ID", d.asset_tag AS "Asset Tag",
                       d.device_name AS "Device Name", br.borrower_name AS "Borrower",
                       dep.name AS "Department",
                       TO_CHAR(br.date_borrowed,'YYYY-MM-DD') AS "Date Borrowed",
                       TO_CHAR(br.expected_return_date,'YYYY-MM-DD') AS "Expected Return",
                       (CURRENT_DATE - br.expected_return_date) AS "Days Overdue"
                FROM borrow_records br
                JOIN devices d ON d.id = br.device_id
                JOIN departments dep ON dep.id = br.department_id
                WHERE br.status = 'Borrowed' AND br.expected_return_date < CURRENT_DATE
                ORDER BY br.expected_return_date
            """, fetch=True)
            self._show_report_dialog("Overdue Devices Report", rows)
        except Exception as e:
            self._warn(str(e))

    def _show_report_dialog(self, title, rows):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(title)
        dlg.resize(920, 520)
        dlg.setStyleSheet("QDialog { background-color: #F7F8FA; }")
        layout = QtWidgets.QVBoxLayout(dlg)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        hdr = QtWidgets.QLabel(title)
        hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #111827;")
        layout.addWidget(hdr)
        layout.addWidget(_divider())

        if not rows:
            layout.addWidget(QtWidgets.QLabel("No data available."))
            dlg.exec_()
            return

        table = QtWidgets.QTableWidget(dlg)
        cols = list(rows[0].keys())
        table.setColumnCount(len(cols))
        table.setHorizontalHeaderLabels(cols)
        table.setRowCount(len(rows))
        table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setHighlightSections(False)
        table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        table.horizontalHeader().setStretchLastSection(True)
        table.setStyleSheet(
            "QTableWidget { background:#FFFFFF; border: 1px solid #E5E7EB;"
            "alternate-background-color: #F9FAFB;"
            "selection-background-color: #EEF2FF; outline: none; }"
            "QTableWidget::item { padding: 10px 14px; border-bottom: 1px solid #F3F4F6; }"
            "QHeaderView::section { background: #F9FAFB; color: #6B7280; font-weight:600;"
            "font-size: 11px; padding: 10px 14px; border: none; border-bottom: 1px solid #E5E7EB; }"
        )
        table.verticalHeader().setDefaultSectionSize(44)

        for r, row in enumerate(rows):
            for c, val in enumerate(row.values()):
                table.setItem(r, c, QtWidgets.QTableWidgetItem(
                    str(val) if val is not None else ""))

        layout.addWidget(table)

        btn_bar = QtWidgets.QHBoxLayout()
        btn_export = QtWidgets.QPushButton("⬇  Export CSV")
        btn_export.setStyleSheet(
            "QPushButton { background:#FFFFFF; color:#374151; border:1px solid #D1D5DB;"
            "padding:8px 18px; font-size:13px; font-weight:500; }"
            "QPushButton:hover { background:#F9FAFB; border-color:#9CA3AF; }"
        )
        btn_close = QtWidgets.QPushButton("Close")
        btn_close.setStyleSheet(
            "QPushButton { background:#3B5BDB; color:#fff; border:none;"
            "padding:8px 18px; font-size:13px; font-weight:500; }"
            "QPushButton:hover { background:#3451C7; }"
        )
        btn_bar.addWidget(btn_export)
        btn_bar.addStretch()
        btn_bar.addWidget(btn_close)
        layout.addLayout(btn_bar)

        btn_close.clicked.connect(dlg.close)
        btn_export.clicked.connect(lambda: self._export_report_csv(title, rows))
        dlg.exec_()

    def _export_report_csv(self, title, rows):
        fname = title.lower().replace(" ", "_") + ".csv"
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, f"Export {title}", fname, "CSV Files (*.csv)"
        )
        if not path or not rows:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        self._info(f"Report exported to {path}")

    # SETTINGS / ABOUT

    def _show_settings(self):
        QtWidgets.QMessageBox.information(
            self, "Settings",
            "Database connection is configured via environment variables:\n\n"
            "  DB_HOST      (default: localhost)\n"
            "  DB_PORT      (default: 5432)\n"
            "  DB_NAME      (default: materials_inventory)\n"
            "  DB_USER      (default: postgres)\n"
            "  DB_PASSWORD\n"
            "  APP_USER     (default: Admin)\n\n"
            f"Connected to: {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}"
        )

    def _show_about(self):
        QtWidgets.QMessageBox.about(
            self, "About",
            "<b>Materials Inventory & Borrowing System</b><br>"
            "IT Department — Asset Management<br><br>"
            "Built with PyQt5 + PostgreSQL"
        )

    # STATUS / MESSAGE HELPERS

    def _status(self, msg):
        self.ui.statusBar.showMessage(msg, 5000)

    def _warn(self, msg):
        QtWidgets.QMessageBox.warning(self, "Warning", msg)

    def _info(self, msg):
        self._status(msg)
        QtWidgets.QMessageBox.information(self, "Success", msg)

    def closeEvent(self, event):
        if DB._conn and not DB._conn.closed:
            DB._conn.close()
        event.accept()


# ENTRY POINT

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")

    try:
        DB.execute("SELECT 1")
    except Exception as e:
        QtWidgets.QMessageBox.critical(
            None, "Database Connection Error",
            f"Could not connect to PostgreSQL:\n\n{e}\n\n"
            "Set DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD "
            "environment variables and restart."
        )
        sys.exit(1)

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())