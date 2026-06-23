# Materials Inventory & Borrowing System

## Setup

### 1. Install dependencies
```
pip install PyQt5 psycopg2-binary
```

### 2. Prepare the database
Run `materials_inventory_db.sql` against PostgreSQL:
```
psql -U postgres -c "CREATE DATABASE materials_inventory;"
psql -U postgres -d materials_inventory -f materials_inventory_db.sql
```

### 3. Configure connection
Set environment variables (or edit DB_CONFIG in main.py):
```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=materials_inventory
DB_USER=postgres
DB_PASSWORD=your_password
APP_USER=YourName
```

### 4. File layout
```
project/
├── main.py                    ← application logic (this file)
├── materials_inventory_ui.py  ← generated UI (the file you had)
└── materials_inventory_db.sql ← database schema
```
Rename the original UI file to `materials_inventory_ui.py`.

### 5. Run
```
python main.py
```

## Features implemented

| Feature | Details |
|---|---|
| Dashboard cards | Total / Available / Borrowed / Overdue counts from `vw_dashboard_counts` |
| Device inventory table | All fields, sortable, colour-coded status |
| Add Device | Full form with validation → INSERT + audit log |
| Edit Device | Select row → loads form → UPDATE + audit log |
| Delete Device | Guard against deleting borrowed devices |
| Borrow Device | Calls `sp_submit_borrow` stored procedure |
| Mark as Returned | Calls `sp_mark_returned` stored procedure |
| Filter borrow records | All / Borrowed / Returned / Overdue |
| Global search | Searches inventory + borrow records simultaneously |
| Navigation tree | Filters inventory by category or borrow status |
| Export inventory | CSV export via File menu or Export button |
| DB backup | Calls `pg_dump` (requires pg_dump on PATH) |
| Reports | Device Summary, Borrow by Department, Overdue list |
| Audit Logs tab | Last 500 entries from `audit_logs` |
