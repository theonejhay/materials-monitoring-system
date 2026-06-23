import sys
import os
import csv
import datetime

import psycopg2
import psycopg2.extras
from PyQt5 import QtCore, QtGui, QtWidgets

# UI
from materials_inventory import Ui_MainWindow

#  DATABASE CONNECTION
DB_CONFIG = {
    "host":     "localhost",
    "port":     5432,
    "dbname":   "materialsMonitoring",
    "user":     "postgres",
    "password": "admin",
}
PERFORMED_BY = "Admin"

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
        """Roll back any aborted transaction so the connection is reusable."""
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
        """Call a stored procedure via CALL."""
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

#  HELPERS

def _fill_table(table_widget, rows, hidden_cols=None):
    """Populate a QTableWidget from a list of dicts."""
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


def _status_color(status):
    colors = {
        "Available":  "#27ae60",
        "Borrowed":   "#e67e22",
        "Overdue":    "#e74c3c",
        "For Repair": "#8e44ad",
        "Defective":  "#c0392b",
        "Disposed":   "#7f8c8d",
        "Reserved":   "#2980b9",
        "Returned":   "#27ae60",
    }
    return colors.get(status, "#000000")


def _colorize_status_col(table_widget, col_index):
    """Paint status cells with a coloured foreground."""
    for r in range(table_widget.rowCount()):
        item = table_widget.item(r, col_index)
        if item:
            item.setForeground(QtGui.QColor(_status_color(item.text())))
            font = item.font()
            font.setBold(True)
            item.setFont(font)

#  MAIN WINDOW

class MainWindow(QtWidgets.QMainWindow):

    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self._connect_signals()
        self._init_dates()
        self._load_all()

    #  SIGNAL WIRING

    def _connect_signals(self):
        ui = self.ui

        # Toolbar buttons
        ui.btnAddDevice.clicked.connect(lambda: ui.tabMain.setCurrentIndex(1))
        ui.btnBorrow.clicked.connect(lambda: ui.tabMain.setCurrentIndex(2))
        ui.btnReturn.clicked.connect(self._open_return_dialog)
        ui.btnExport.clicked.connect(self._export_inventory)
        ui.btnSearch.clicked.connect(self._search)
        ui.lineSearch.returnPressed.connect(self._search)

        # Add Device tab
        ui.btnSaveDevice.clicked.connect(self._save_device)
        ui.btnClearDeviceForm.clicked.connect(self._clear_device_form)

        # Borrow Device tab
        ui.btnSubmitBorrow.clicked.connect(self._submit_borrow)
        ui.btnClearBorrowForm.clicked.connect(self._clear_borrow_form)

        # Borrowing Records tab
        ui.btnMarkReturned.clicked.connect(self._mark_returned)
        ui.cmbFilterStatus.currentIndexChanged.connect(self._load_borrow_records)

        # Navigation tree
        ui.treeNavigation.itemClicked.connect(self._nav_clicked)

        # Menu actions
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

    #  LOAD / REFRESH  DATA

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

    # ── INVENTORY TABLE ───────────────────────────────────────────────────────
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
        params = []
        conditions = []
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

    # BORROW RECORDS TABLE
    def _load_borrow_records(self):
        status_map = {
            0: None,
            1: "Borrowed",
            2: "Returned",
            3: "Overdue",
        }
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

    #  AUDIT LOGS TABLE
    def _load_audit_logs(self):
        sql = """
            SELECT id            AS "Log ID",
                   TO_CHAR(timestamp_utc,'YYYY-MM-DD HH24:MI:SS') AS "Timestamp",
                   action        AS "Action",
                   module        AS "Module",
                   COALESCE(asset_tag,'—') AS "Asset Tag",
                   performed_by  AS "Performed By",
                   details       AS "Details"
            FROM audit_logs
            ORDER BY id DESC
            LIMIT 500
        """
        try:
            rows = DB.execute(sql, fetch=True)
            _fill_table(self.ui.tableLogs, rows)
        except Exception as e:
            self._status(f"Load logs error: {e}")

    #  DEVICE (Borrow form)
    def _populate_device_combo(self):
        try:
            rows = DB.execute(
                "SELECT asset_tag, device_name FROM devices "
                "WHERE status = 'Available' ORDER BY asset_tag",
                fetch=True
            )
            cmb = self.ui.cmbSelectDevice
            cmb.clear()
            cmb.addItem("-- Select Available Device --")
            for r in rows:
                cmb.addItem(f"{r['asset_tag']} — {r['device_name']}", r['asset_tag'])
        except Exception as e:
            self._status(f"Device combo error: {e}")

    #  ADD DEVICE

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

        # Validation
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

            self._info(f"Device '{asset_tag}' saved to inventory.")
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

    #  EDIT / DELETE DEVICE

    def _edit_selected_device(self):
        """Load selected row into Add Device tab for editing."""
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

        d  = rows[0]
        ui = self.ui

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

        # Swap Save button to UPDATE mode
        try:
            ui.btnSaveDevice.clicked.disconnect()
        except TypeError:
            pass
        ui.btnSaveDevice.setText("Update Device")
        ui.btnSaveDevice.clicked.connect(
            lambda: self._update_device(asset_tag))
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

    #  BORROW DEVICE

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

        # Device from  — store asset_tag in itemData
        cmb_idx = ui.cmbSelectDevice.currentIndex()
        asset_tag = ui.cmbSelectDevice.itemData(cmb_idx)

        # Validation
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
                contact or None,
                date_borr,
                date_ret or None,
                purpose, use_loc, PERFORMED_BY
            ))
            self._info(f"Borrow request submitted for '{asset_tag}'.")
            self._clear_borrow_form()
            self._load_all()
            # to Borrowing Records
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

    #  RETURN DEVICE — toolbar button / menu opens the search dialog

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
            return self._warn("There are no currently borrowed devices to return.")

        #  build dialog
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Return Borrowed Device")
        dlg.setMinimumSize(950, 560)
        dlg.setStyleSheet("QDialog { background-color: #FBF8EF; }")

        layout = QtWidgets.QVBoxLayout(dlg)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # title
        lbl_title = QtWidgets.QLabel("Return Borrowed Device")
        lbl_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #000;")
        layout.addWidget(lbl_title)

        lbl_hint = QtWidgets.QLabel(
            "Select a record below, update condition if needed, then click Confirm Return.")
        lbl_hint.setStyleSheet("font-size: 12px; color: #555;")
        layout.addWidget(lbl_hint)

        # borrowed records table
        cols = ["Txn ID", "Asset Tag", "Device Name", "Borrower",
                "Designation", "Department", "Date Borrowed",
                "Expected Return", "Status"]
        tbl = QtWidgets.QTableWidget(len(records), len(cols))
        tbl.setHorizontalHeaderLabels(cols)
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        tbl.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        tbl.setAlternatingRowColors(True)
        tbl.setShowGrid(False)
        tbl.verticalHeader().setVisible(False)
        tbl.horizontalHeader().setStretchLastSection(True)
        tbl.setStyleSheet(
            "QTableWidget { background:#FBF8EF; font-size:12px; }"
            "QHeaderView::section { background:#FBF8EF; font-weight:700; "
            "border-bottom:2px solid #000; padding:5px; }"
            "QTableWidget::item { padding:5px 8px; border-bottom:1px solid #ddd; }"
        )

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
                if val in ("Overdue",):
                    item.setForeground(QtGui.QColor("#e74c3c"))
                    f = item.font(); f.setBold(True); item.setFont(f)
                elif val == "Borrowed":
                    item.setForeground(QtGui.QColor("#e67e22"))
                    f = item.font(); f.setBold(True); item.setFont(f)
                tbl.setItem(r, c, item)

        tbl.resizeColumnsToContents()
        layout.addWidget(tbl)

        #  detail panel (shown after row selected)
        detail_frame = QtWidgets.QFrame()
        detail_frame.setStyleSheet(
            "QFrame { background:#fff; border:1px solid #ccc; border-radius:6px; }"
        )
        detail_frame.setVisible(False)
        detail_layout = QtWidgets.QVBoxLayout(detail_frame)
        detail_layout.setContentsMargins(14, 10, 14, 10)
        detail_layout.setSpacing(10)

        lbl_detail_title = QtWidgets.QLabel("Return Details")
        lbl_detail_title.setStyleSheet("font-size:13px; font-weight:700;")
        detail_layout.addWidget(lbl_detail_title)

        info_row = QtWidgets.QHBoxLayout()

        # left: read-only summary labels
        lbl_summary = QtWidgets.QLabel()
        lbl_summary.setStyleSheet("font-size:12px; color:#333;")
        lbl_summary.setWordWrap(True)
        info_row.addWidget(lbl_summary, 2)

        # right: editable fields
        right_col = QtWidgets.QVBoxLayout()
        right_col.setSpacing(8)

        # return date
        row_date = QtWidgets.QHBoxLayout()
        row_date.addWidget(QtWidgets.QLabel("Return Date:"))
        date_returned = QtWidgets.QDateEdit()
        date_returned.setCalendarPopup(True)
        date_returned.setDate(QtCore.QDate.currentDate())
        date_returned.setDisplayFormat("yyyy-MM-dd")
        date_returned.setStyleSheet(
            "QDateEdit { border:1px solid #999; border-radius:4px; padding:4px 8px; }"
        )
        row_date.addWidget(date_returned)
        right_col.addLayout(row_date)

        # device condition on return
        row_cond = QtWidgets.QHBoxLayout()
        row_cond.addWidget(QtWidgets.QLabel("Device Condition:"))
        cmb_condition = QtWidgets.QComboBox()
        cmb_condition.addItems(["New", "Good", "Fair", "For Repair", "Defective"])
        cmb_condition.setStyleSheet(
            "QComboBox { border:1px solid #999; border-radius:4px; padding:4px 8px; }"
        )
        row_cond.addWidget(cmb_condition)
        right_col.addLayout(row_cond)

        # return notes
        row_notes = QtWidgets.QHBoxLayout()
        row_notes.addWidget(QtWidgets.QLabel("Return Notes:"))
        txt_notes = QtWidgets.QTextEdit()
        txt_notes.setPlaceholderText(
            "Optional — describe device condition on return, accessories included, etc.")
        txt_notes.setFixedHeight(60)
        txt_notes.setStyleSheet(
            "QTextEdit { border:1px solid #999; border-radius:4px; padding:4px; font-size:12px; }"
        )
        row_notes.addWidget(txt_notes)
        right_col.addLayout(row_notes)

        info_row.addLayout(right_col, 3)
        detail_layout.addLayout(info_row)
        layout.addWidget(detail_frame)

        #  button bar
        btn_bar = QtWidgets.QHBoxLayout()
        btn_bar.addStretch()

        btn_cancel = QtWidgets.QPushButton("Cancel")
        btn_cancel.setFixedWidth(100)
        btn_cancel.setStyleSheet(
            "QPushButton { background:#eee; border:1px solid #aaa; "
            "border-radius:5px; padding:7px 16px; font-size:12px; }"
            "QPushButton:hover { background:#ddd; }"
        )

        btn_confirm = QtWidgets.QPushButton("✔  Confirm Return")
        btn_confirm.setFixedWidth(160)
        btn_confirm.setEnabled(False)
        btn_confirm.setStyleSheet(
            "QPushButton { background:#27ae60; color:#fff; border:none; "
            "border-radius:5px; padding:7px 16px; font-size:12px; font-weight:700; }"
            "QPushButton:hover { background:#219a52; }"
            "QPushButton:disabled { background:#aaa; }"
        )

        btn_bar.addWidget(btn_cancel)
        btn_bar.addWidget(btn_confirm)
        layout.addLayout(btn_bar)

        # state tracking
        selected_txn_id   = [None]
        selected_asset_tag = [None]
        selected_condition = [None]   # current condition of the device

        def on_row_selected():
            rows_sel = tbl.selectedItems()
            if not rows_sel:
                detail_frame.setVisible(False)
                btn_confirm.setEnabled(False)
                return

            r = tbl.currentRow()
            rec = records[r]
            selected_txn_id[0]    = rec["txn_id"]
            selected_asset_tag[0] = rec["asset_tag"]
            selected_condition[0] = rec["condition"]

            # pre-select the current condition in the combo
            idx = cmb_condition.findText(rec["condition"])
            if idx >= 0:
                cmb_condition.setCurrentIndex(idx)

            # overdue warning label
            overdue_warn = ""
            if rec["status"] == "Overdue":
                overdue_warn = (
                    f'\n<span style="color:#e74c3c; font-weight:700;">'
                    f'⚠ OVERDUE — Expected: {rec["expected_return"]}</span>'
                )

            lbl_summary.setText(
                f"<b>Txn #:</b> {rec['txn_id']}<br>"
                f"<b>Device:</b> {rec['device_name']} ({rec['asset_tag']})<br>"
                f"<b>Borrower:</b> {rec['borrower_name']}<br>"
                f"<b>Dept:</b> {rec['department']} — {rec['designation']}<br>"
                f"<b>Borrowed:</b> {rec['date_borrowed']}<br>"
                f"<b>Expected Return:</b> {rec['expected_return'] or '—'}"
                f"{overdue_warn}"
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
                f"Return Date : {ret_date}\n"
                f"Condition   : {new_cond}"
                + (f"\nNotes       : {notes}" if notes else ""),
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
            )
            if reply != QtWidgets.QMessageBox.Yes:
                return

            try:
                # 1. call the stored procedure
                DB.callproc("sp_mark_returned", (txn_id, PERFORMED_BY))

                # 2. override actual_return_date with the user-chosen date
                DB.execute(
                    "UPDATE borrow_records SET actual_return_date = %s WHERE id = %s",
                    (ret_date, txn_id)
                )

                # 3. update device condition if it changed
                if new_cond != selected_condition[0]:
                    DB.execute(
                        "UPDATE devices SET condition_id = "
                        "(SELECT id FROM condition_types WHERE name = %s) "
                        "WHERE asset_tag = %s",
                        (new_cond, asset_tag)
                    )

                # 4. append notes to audit log if provided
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
                    f"Transaction #{txn_id} — {asset_tag} has been marked as Returned.\n"
                    f"Device condition recorded: {new_cond}."
                )

            except Exception as e:
                DB.rollback()
                self._warn(f"Return failed: {e}")

        btn_confirm.clicked.connect(on_confirm)
        btn_cancel.clicked.connect(dlg.reject)

        dlg.exec_()

    #  MARK RETURNED (quick button inside Borrowing Records tab)

    def _mark_returned(self):
        """Quick return from the Borrowing Records table — opens the full dialog
        pre-filtered to the selected transaction."""
        row = self.ui.tableBorrowRecords.currentRow()
        if row < 0:
            # No row selected — just open the dialog normally
            self._open_return_dialog()
            return

        status_item = self.ui.tableBorrowRecords.item(row, 11)
        if status_item and status_item.text() == "Returned":
            return self._warn("This record is already marked as Returned.")

        # Open the full dialog so the user gets condition / notes fields
        self._open_return_dialog()

    #  SEARCH

    def _search(self):
        term = self.ui.lineSearch.text().strip()
        if not term:
            self._load_inventory()
            return

        # Search inventory
        self._load_inventory(search=term)

        # Also search borrow records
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
            self._status(f"Search borrow error: {e}")

    #  NAVIGATION TREE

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
        elif text in ("Device Summary", "Borrow History", "Audit Logs"):
            ui.tabMain.setCurrentIndex(4)
        elif text == "Settings":
            self._show_settings()

    #  EXPORT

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
            self, "Backup Database SQL Dump",
            f"backup_{ts}.sql", "SQL Files (*.sql)"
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
                SELECT br.id            AS "Txn ID",
                       d.asset_tag      AS "Asset Tag",
                       d.device_name    AS "Device Name",
                       br.borrower_name AS "Borrower",
                       dep.name         AS "Department",
                       TO_CHAR(br.date_borrowed,'YYYY-MM-DD')        AS "Date Borrowed",
                       TO_CHAR(br.expected_return_date,'YYYY-MM-DD') AS "Expected Return",
                       (CURRENT_DATE - br.expected_return_date)       AS "Days Overdue"
                FROM borrow_records br
                JOIN devices d     ON d.id   = br.device_id
                JOIN departments dep ON dep.id = br.department_id
                WHERE br.status = 'Borrowed'
                  AND br.expected_return_date < CURRENT_DATE
                ORDER BY br.expected_return_date
            """, fetch=True)
            self._show_report_dialog("Overdue Devices Report", rows)
        except Exception as e:
            self._warn(str(e))

    def _show_report_dialog(self, title, rows):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(title)
        dlg.resize(900, 500)
        layout = QtWidgets.QVBoxLayout(dlg)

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
        table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        table.horizontalHeader().setStretchLastSection(True)

        for r, row in enumerate(rows):
            for c, val in enumerate(row.values()):
                table.setItem(r, c, QtWidgets.QTableWidgetItem(
                    str(val) if val is not None else ""))

        layout.addWidget(table)

        btn_bar = QtWidgets.QHBoxLayout()
        btn_export = QtWidgets.QPushButton("Export CSV")
        btn_close  = QtWidgets.QPushButton("Close")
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

    #  SETTINGS / ABOUT

    def _show_settings(self):
        QtWidgets.QMessageBox.information(
            self, "Settings",
            "Database connection settings are configured via environment variables:\n\n"
            "  DB_HOST      (default: localhost)\n"
            "  DB_PORT      (default: 5432)\n"
            "  DB_NAME      (default: materials_inventory)\n"
            "  DB_USER      (default: postgres)\n"
            "  DB_PASSWORD\n"
            "  APP_USER     (default: Admin)\n\n"
            f"Currently connected to: {DB_CONFIG['dbname']}@{DB_CONFIG['host']}"
        )

    def _show_about(self):
        QtWidgets.QMessageBox.about(
            self, "About",
            "<b>Materials Inventory & Borrowing System</b><br>"
            "IT Department — Asset Management<br><br>"
            "Built with PyQt5 + PostgreSQL"
        )


    #  STATUS / MESSAGE HELPERS

    def _status(self, msg):
        self.ui.statusBar.showMessage(msg, 5000)

    def _warn(self, msg):
        QtWidgets.QMessageBox.warning(self, "Warning", msg)

    def _info(self, msg):
        self._status(msg)
        QtWidgets.QMessageBox.information(self, "Success", msg)

    #  CLOSE EVENT — clean up DB connection

    def closeEvent(self, event):
        if DB._conn and not DB._conn.closed:
            DB._conn.close()
        event.accept()

#  ENTRY POINT

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")

    # Test DB connection before showing window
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
