-- =============================================================
--  MATERIALS INVENTORY & BORROWING SYSTEM
--  PostgreSQL Database Schema
--  Generated from: materials_inventory.ui
--  Target: IT Department – Asset Management
-- =============================================================

-- Drop existing objects in reverse dependency order (safe re-run)
DROP TABLE IF EXISTS audit_logs          CASCADE;
DROP TABLE IF EXISTS borrow_records      CASCADE;
DROP TABLE IF EXISTS devices             CASCADE;
DROP TABLE IF EXISTS classification_types CASCADE;
DROP TABLE IF EXISTS departments         CASCADE;
DROP TABLE IF EXISTS condition_types     CASCADE;

-- =============================================================
--  LOOKUP TABLES
-- =============================================================

-- Device Classifications  (matches cmbClassification in UI)
CREATE TABLE classification_types (
    id               SERIAL        PRIMARY KEY,
    name             VARCHAR(60)   NOT NULL UNIQUE,
    display_order    SMALLINT      NOT NULL DEFAULT 0
);

INSERT INTO classification_types (name, display_order) VALUES
    ('PC Unit',            1),
    ('Laptop',             2),
    ('POS Printer',        3),
    ('Dot Matrix Printer', 4),
    ('Inkjet Printer',     5),
    ('Laser Printer',      6),
    ('Monitor',            7),
    ('UPS',                8),
    ('Network Switch',     9),
    ('Router',            10),
    ('External HDD',      11),
    ('Projector',         12),
    ('Camera',            13),
    ('Other',             14);


-- Device Condition  (matches cmbCondition in UI)
CREATE TABLE condition_types (
    id               SERIAL        PRIMARY KEY,
    name             VARCHAR(40)   NOT NULL UNIQUE,
    display_order    SMALLINT      NOT NULL DEFAULT 0
);

INSERT INTO condition_types (name, display_order) VALUES
    ('New',        1),
    ('Good',       2),
    ('Fair',       3),
    ('For Repair', 4),
    ('Defective',  5);


-- Departments  (matches cmbBorrowerDept in UI)
CREATE TABLE departments (
    id               SERIAL        PRIMARY KEY,
    name             VARCHAR(80)   NOT NULL UNIQUE,
    display_order    SMALLINT      NOT NULL DEFAULT 0
);

INSERT INTO departments (name, display_order) VALUES
    ('Booking Office', 1),
    ('Accounting',     2),
    ('IT Department',  3),
    ('Operations',     4),
    ('Management',     5),
    ('HR',             6),
    ('Other',          7);


-- =============================================================
--  CORE TABLE: DEVICES  (Device Inventory tab / Add Device tab)
-- =============================================================
--
--  UI columns mapped:
--    Asset Tag        → asset_tag
--    Device Name      → device_name
--    Classification   → classification_id  (FK)
--    Brand / Model    → brand_model
--    Serial No.       → serial_number
--    Purpose          → purpose
--    Designation      → designation
--    Location         → physical_location
--    Status           → status
--    Date Acquired    → date_acquired
--    Condition        → condition_id       (FK)
--    Supplier/Source  → supplier
--    Acquisition Cost → acquisition_cost
--    Remarks/Notes    → remarks
-- =============================================================

CREATE TABLE devices (
    id                  SERIAL          PRIMARY KEY,

    -- Identity
    asset_tag           VARCHAR(50)     NOT NULL UNIQUE,        -- e.g. IT-PC-2024-001
    device_name         VARCHAR(120)    NOT NULL,               -- e.g. Epson LX-310
    classification_id   INTEGER         NOT NULL
                            REFERENCES classification_types(id)
                            ON UPDATE CASCADE ON DELETE RESTRICT,
    brand_model         VARCHAR(120),                           -- e.g. Epson / LX-310
    serial_number       VARCHAR(100),

    -- Deployment info
    purpose             VARCHAR(200),                           -- e.g. Ticketing, Accounting
    designation         VARCHAR(200),                           -- e.g. Booking Office - Counter 2
    physical_location   VARCHAR(200),                           -- e.g. 2nd Floor Server Room

    -- Acquisition
    date_acquired       DATE,
    supplier            VARCHAR(150),
    acquisition_cost    NUMERIC(12, 2)  DEFAULT 0.00,

    -- State
    condition_id        INTEGER         NOT NULL
                            REFERENCES condition_types(id)
                            ON UPDATE CASCADE ON DELETE RESTRICT,
    status              VARCHAR(20)     NOT NULL DEFAULT 'Available'
                            CHECK (status IN ('Available', 'Borrowed', 'For Repair',
                                              'Defective', 'Disposed', 'Reserved')),

    -- Meta
    remarks             TEXT,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

-- Trigger: auto-update updated_at
CREATE OR REPLACE FUNCTION trg_set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER devices_set_updated_at
    BEFORE UPDATE ON devices
    FOR EACH ROW EXECUTE FUNCTION trg_set_updated_at();

-- Indexes
CREATE INDEX idx_devices_asset_tag        ON devices (asset_tag);
CREATE INDEX idx_devices_classification   ON devices (classification_id);
CREATE INDEX idx_devices_status           ON devices (status);
CREATE INDEX idx_devices_condition        ON devices (condition_id);


-- =============================================================
--  CORE TABLE: BORROW RECORDS  (Borrow Device tab / Borrowing Records tab)
-- =============================================================
--
--  UI columns mapped (tableBorrowRecords):
--    Txn ID           → id
--    Device Name      → devices.device_name  (via FK)
--    Asset Tag        → devices.asset_tag    (via FK)
--    Borrower Name    → borrower_name
--    Designation      → borrower_designation
--    Department       → department_id        (FK)
--    Date Borrowed    → date_borrowed
--    Expected Return  → expected_return_date
--    Date Returned    → actual_return_date
--    Purpose          → borrow_purpose
--    Location Used    → use_location
--    Status           → status
--
--  Additional fields from the Borrow Device form:
--    Contact No.      → borrower_contact
-- =============================================================

CREATE TABLE borrow_records (
    id                      SERIAL          PRIMARY KEY,

    -- Device reference
    device_id               INTEGER         NOT NULL
                                REFERENCES devices(id)
                                ON UPDATE CASCADE ON DELETE RESTRICT,

    -- Borrower information
    borrower_name           VARCHAR(150)    NOT NULL,
    borrower_designation    VARCHAR(150)    NOT NULL,           -- e.g. Ticketing Agent
    department_id           INTEGER         NOT NULL
                                REFERENCES departments(id)
                                ON UPDATE CASCADE ON DELETE RESTRICT,
    borrower_contact        VARCHAR(60),                        -- Mobile / local extension

    -- Transaction dates
    date_borrowed           DATE            NOT NULL,
    expected_return_date    DATE,
    actual_return_date      DATE,

    -- Usage details
    borrow_purpose          TEXT            NOT NULL,
    use_location            VARCHAR(200)    NOT NULL,           -- e.g. Port 1 Booking Counter

    -- State
    status                  VARCHAR(20)     NOT NULL DEFAULT 'Borrowed'
                                CHECK (status IN ('Borrowed', 'Returned', 'Overdue')),

    -- Meta
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE TRIGGER borrow_records_set_updated_at
    BEFORE UPDATE ON borrow_records
    FOR EACH ROW EXECUTE FUNCTION trg_set_updated_at();

-- Indexes
CREATE INDEX idx_borrow_device_id    ON borrow_records (device_id);
CREATE INDEX idx_borrow_status       ON borrow_records (status);
CREATE INDEX idx_borrow_borrower     ON borrow_records (borrower_name);
CREATE INDEX idx_borrow_date         ON borrow_records (date_borrowed);
CREATE INDEX idx_borrow_dept         ON borrow_records (department_id);


-- =============================================================
--  CORE TABLE: AUDIT LOGS  (Audit Logs tab / tableLogs)
-- =============================================================
--
--  UI columns mapped:
--    Log ID        → id
--    Timestamp     → created_at
--    Action        → action
--    Module        → module
--    Asset Tag     → asset_tag  (denormalized for log integrity)
--    Performed By  → performed_by
--    Details       → details
-- =============================================================

CREATE TABLE audit_logs (
    id              BIGSERIAL       PRIMARY KEY,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    action          VARCHAR(80)     NOT NULL,               -- e.g. ADD_DEVICE, BORROW, RETURN, DELETE
    module          VARCHAR(60)     NOT NULL,               -- e.g. Inventory, Borrowing, System
    asset_tag       VARCHAR(50),                            -- denormalized; kept even if device deleted
    performed_by    VARCHAR(150)    NOT NULL DEFAULT 'System',
    details         TEXT
);

-- Indexes
CREATE INDEX idx_logs_created_at  ON audit_logs (created_at DESC);
CREATE INDEX idx_logs_action      ON audit_logs (action);
CREATE INDEX idx_logs_asset_tag   ON audit_logs (asset_tag);


-- =============================================================
--  HELPER VIEW: INVENTORY REGISTER
--  (Mirrors the 11-column tableInventory in the UI)
-- =============================================================

CREATE OR REPLACE VIEW vw_inventory_register AS
SELECT
    d.asset_tag                         AS "Asset Tag",
    d.device_name                       AS "Device Name",
    ct.name                             AS "Classification",
    d.brand_model                       AS "Brand / Model",
    d.serial_number                     AS "Serial No.",
    d.purpose                           AS "Purpose",
    d.designation                       AS "Designation",
    d.physical_location                 AS "Location",
    d.status                            AS "Status",
    TO_CHAR(d.date_acquired, 'YYYY-MM-DD') AS "Date Acquired",
    cnd.name                            AS "Condition"
FROM devices d
JOIN classification_types ct  ON ct.id  = d.classification_id
JOIN condition_types       cnd ON cnd.id = d.condition_id;


-- =============================================================
--  HELPER VIEW: BORROW RECORDS
--  (Mirrors the 12-column tableBorrowRecords in the UI)
-- =============================================================

CREATE OR REPLACE VIEW vw_borrow_records AS
SELECT
    br.id                                           AS "Txn ID",
    d.device_name                                   AS "Device Name",
    d.asset_tag                                     AS "Asset Tag",
    br.borrower_name                                AS "Borrower Name",
    br.borrower_designation                         AS "Designation",
    dep.name                                        AS "Department",
    TO_CHAR(br.date_borrowed,        'YYYY-MM-DD')  AS "Date Borrowed",
    TO_CHAR(br.expected_return_date, 'YYYY-MM-DD')  AS "Expected Return",
    TO_CHAR(br.actual_return_date,   'YYYY-MM-DD')  AS "Date Returned",
    br.borrow_purpose                               AS "Purpose",
    br.use_location                                 AS "Location Used",
    br.status                                       AS "Status"
FROM borrow_records br
JOIN devices    d   ON d.id   = br.device_id
JOIN departments dep ON dep.id = br.department_id;


-- =============================================================
--  HELPER VIEW: DASHBOARD CARD COUNTS
--  (Mirrors the 4 summary cards: Total, Available, Borrowed, Overdue)
-- =============================================================

CREATE OR REPLACE VIEW vw_dashboard_counts AS
SELECT
    COUNT(*)                                            AS total_devices,
    COUNT(*) FILTER (WHERE status = 'Available')        AS available,
    COUNT(*) FILTER (WHERE status = 'Borrowed')         AS borrowed,
    (
        SELECT COUNT(*) FROM borrow_records
        WHERE status = 'Borrowed'
          AND expected_return_date < CURRENT_DATE
    )                                                   AS overdue
FROM devices;


-- =============================================================
--  STORED PROCEDURE: SUBMIT BORROW REQUEST
--  Encapsulates: device status update + borrow record insert
--               + audit log entry in a single transaction.
-- =============================================================

CREATE OR REPLACE PROCEDURE sp_submit_borrow(
    p_asset_tag             VARCHAR,
    p_borrower_name         VARCHAR,
    p_borrower_designation  VARCHAR,
    p_department_name       VARCHAR,
    p_borrower_contact      VARCHAR,
    p_date_borrowed         DATE,
    p_expected_return_date  DATE,
    p_borrow_purpose        TEXT,
    p_use_location          VARCHAR,
    p_performed_by          VARCHAR DEFAULT 'System'
)
LANGUAGE plpgsql AS $$
DECLARE
    v_device_id     INTEGER;
    v_dept_id       INTEGER;
    v_device_status VARCHAR(20);
BEGIN
    -- Resolve device
    SELECT id, status INTO v_device_id, v_device_status
    FROM devices WHERE asset_tag = p_asset_tag;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Device with asset tag "%" not found.', p_asset_tag;
    END IF;

    IF v_device_status <> 'Available' THEN
        RAISE EXCEPTION 'Device "%" is not available for borrowing (current status: %).', p_asset_tag, v_device_status;
    END IF;

    -- Resolve department
    SELECT id INTO v_dept_id FROM departments WHERE name = p_department_name;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Department "%" not found.', p_department_name;
    END IF;

    -- Insert borrow record
    INSERT INTO borrow_records (
        device_id, borrower_name, borrower_designation, department_id,
        borrower_contact, date_borrowed, expected_return_date,
        borrow_purpose, use_location, status
    ) VALUES (
        v_device_id, p_borrower_name, p_borrower_designation, v_dept_id,
        p_borrower_contact, p_date_borrowed, p_expected_return_date,
        p_borrow_purpose, p_use_location, 'Borrowed'
    );

    -- Update device status
    UPDATE devices SET status = 'Borrowed' WHERE id = v_device_id;

    -- Log the action
    INSERT INTO audit_logs (action, module, asset_tag, performed_by, details)
    VALUES (
        'BORROW', 'Borrowing', p_asset_tag, p_performed_by,
        FORMAT('Borrowed by %s (%s) on %s. Expected return: %s.',
               p_borrower_name, p_department_name,
               p_date_borrowed, p_expected_return_date)
    );
END;
$$;


-- =============================================================
--  STORED PROCEDURE: MARK DEVICE RETURNED
--  Marks borrow record as Returned, resets device to Available,
--  and writes an audit log entry.
-- =============================================================

CREATE OR REPLACE PROCEDURE sp_mark_returned(
    p_borrow_id     INTEGER,
    p_performed_by  VARCHAR DEFAULT 'System'
)
LANGUAGE plpgsql AS $$
DECLARE
    v_device_id INTEGER;
    v_asset_tag  VARCHAR(50);
    v_status     VARCHAR(20);
BEGIN
    SELECT br.device_id, d.asset_tag, br.status
      INTO v_device_id, v_asset_tag, v_status
    FROM borrow_records br
    JOIN devices d ON d.id = br.device_id
    WHERE br.id = p_borrow_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Borrow record ID % not found.', p_borrow_id;
    END IF;

    IF v_status = 'Returned' THEN
        RAISE EXCEPTION 'Borrow record ID % is already marked as Returned.', p_borrow_id;
    END IF;

    UPDATE borrow_records
       SET status = 'Returned', actual_return_date = CURRENT_DATE
     WHERE id = p_borrow_id;

    UPDATE devices
       SET status = 'Available'
     WHERE id = v_device_id;

    INSERT INTO audit_logs (action, module, asset_tag, performed_by, details)
    VALUES (
        'RETURN', 'Borrowing', v_asset_tag, p_performed_by,
        FORMAT('Borrow record #%s marked as Returned on %s.', p_borrow_id, CURRENT_DATE)
    );
END;
$$;


-- =============================================================
--  AUTOMATIC OVERDUE FLAG
--  Run this via a scheduled job (pg_cron or external scheduler)
--  to auto-update borrow records past their expected return date.
-- =============================================================

CREATE OR REPLACE PROCEDURE sp_flag_overdue(
    p_performed_by VARCHAR DEFAULT 'System'
)
LANGUAGE plpgsql AS $$
DECLARE
    v_count INTEGER;
BEGIN
    UPDATE borrow_records
       SET status = 'Overdue'
     WHERE status = 'Borrowed'
       AND expected_return_date < CURRENT_DATE;

    GET DIAGNOSTICS v_count = ROW_COUNT;

    IF v_count > 0 THEN
        INSERT INTO audit_logs (action, module, asset_tag, performed_by, details)
        VALUES (
            'AUTO_FLAG_OVERDUE', 'System', NULL, p_performed_by,
            FORMAT('%s borrow record(s) flagged as Overdue on %s.', v_count, CURRENT_DATE)
        );
    END IF;
END;
$$;


-- =============================================================
--  SAMPLE DATA  (optional — comment out for production)
-- =============================================================

-- Sample devices
INSERT INTO devices (asset_tag, device_name, classification_id, brand_model,
                     serial_number, purpose, designation, physical_location,
                     date_acquired, supplier, acquisition_cost, condition_id, status)
VALUES
    ('IT-PC-2024-001', 'Desktop PC - Counter 1', 1, 'ASUS / D500TC',
     'SN-ASUS-00123', 'Ticketing', 'Booking Office - Counter 1',
     '1st Floor Booking Area', '2024-01-10', 'TechHub Cebu', 32000.00, 2, 'Available'),

    ('IT-LT-2024-002', 'Supervisor Laptop', 2, 'Lenovo / ThinkPad E15',
     'SN-LEN-99871', 'Supervision & Reporting', 'Operations Supervisor',
     '2nd Floor Operations', '2024-03-05', 'Villman Computers', 55000.00, 1, 'Available'),

    ('IT-PRT-2023-003', 'POS Printer - Counter 3', 3, 'Epson / TM-T82X',
     'SN-EPS-55432', 'Receipt Printing', 'Booking Office - Counter 3',
     '1st Floor Booking Area', '2023-08-15', 'Epson PH', 8500.00, 2, 'Available'),

    ('IT-NW-2022-004', 'Core Switch', 9, 'Cisco / SG350-28',
     'SN-CSC-20091', 'Network Core', 'IT Department - Server Room',
     '2nd Floor Server Room', '2022-11-20', 'DataLink Inc.', 42000.00, 2, 'Available');


-- Sample borrow record (for the borrowed POS printer)
CALL sp_submit_borrow(
    'IT-PRT-2023-003',
    'Maria Santos',
    'Ticketing Agent',
    'Booking Office',
    '09171234567',
    (CURRENT_DATE - INTERVAL '3 days')::DATE,
    (CURRENT_DATE + INTERVAL '4 days')::DATE,
    'Temporary use while Counter 3 printer is repaired.',
    'Port 1 Booking Counter',
    'Admin'
);

-- =============================================================
--  END OF SCHEMA
-- =============================================================
