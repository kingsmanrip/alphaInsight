import sqlite3
from datetime import datetime

DATABASE_NAME = 'attendance.db'

def get_db_connection():
    """Creates a database connection."""
    conn = sqlite3.connect(DATABASE_NAME, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the database and creates tables if they don't exist."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Create tables if they don't exist
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            is_manager BOOLEAN NOT NULL DEFAULT 0,
            pay_rate REAL NOT NULL DEFAULT 0,
            crew TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS clocking_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            clock_in TIMESTAMP NOT NULL,
            clock_out TIMESTAMP,
            work_day REAL,
            FOREIGN KEY (employee_id) REFERENCES employees (id)
        )
    ''')

    # Check if the database is already seeded
    cursor.execute("SELECT COUNT(*) FROM employees")
    if cursor.fetchone()[0] == 0:
        # --- Initial Data Population ---
        initial_employees = [
            {'id': 1, 'name': 'James Jarrell', 'is_manager': True, 'pay_rate': 0},
            {'id': 2, 'name': 'Austin Wheat', 'is_manager': False, 'pay_rate': 0},
            {'id': 3, 'name': 'Thomas King', 'is_manager': False, 'pay_rate': 0},
        ]

        initial_clocking_records = [
            {'employee_id': 1, 'clock_in': datetime(2025, 9, 15, 8, 7), 'clock_out': datetime(2025, 9, 15, 18, 22), 'work_day': 1},
            {'employee_id': 2, 'clock_in': datetime(2025, 9, 15, 8, 7), 'clock_out': datetime(2025, 9, 15, 13, 12), 'work_day': 0.5},
            {'employee_id': 1, 'clock_in': datetime(2025, 9, 16, 8, 0), 'clock_out': datetime(2025, 9, 16, 17, 0), 'work_day': 1},
        ]

        cursor.executemany('INSERT INTO employees (id, name, is_manager, pay_rate) VALUES (:id, :name, :is_manager, :pay_rate)', initial_employees)
        cursor.executemany('INSERT INTO clocking_records (employee_id, clock_in, clock_out, work_day) VALUES (:employee_id, :clock_in, :clock_out, :work_day)', initial_clocking_records)

    # --- Check for 'crew' column and add if it doesn't exist ---
    cursor.execute("PRAGMA table_info(employees)")
    columns = [column[1] for column in cursor.fetchall()]
    if 'crew' not in columns:
        cursor.execute("ALTER TABLE employees ADD COLUMN crew TEXT")

    conn.commit()
    conn.close()


# --- Employee Functions ---

def get_all_employees():
    conn = get_db_connection()
    employees = conn.execute('SELECT * FROM employees ORDER BY name').fetchall()
    conn.close()
    return employees

def add_employee(name):
    conn = get_db_connection()
    # Get the max ID and add 1 to it for the new employee
    new_id = (conn.execute('SELECT MAX(id) FROM employees').fetchone()[0] or 0) + 1
    conn.execute('INSERT INTO employees (id, name, is_manager, pay_rate) VALUES (?, ?, ?, ?)', (new_id, name, False, 0))
    conn.commit()
    conn.close()

def remove_employee(employee_id):
    conn = get_db_connection()
    conn.execute('DELETE FROM clocking_records WHERE employee_id = ?', (employee_id,))
    conn.execute('DELETE FROM employees WHERE id = ?', (employee_id,))
    conn.commit()
    conn.close()

def toggle_manager_status(employee_id):
    conn = get_db_connection()
    # Fetch the current status first
    current_status = conn.execute('SELECT is_manager FROM employees WHERE id = ?', (employee_id,)).fetchone()['is_manager']
    # Toggle it
    conn.execute('UPDATE employees SET is_manager = ? WHERE id = ?', (not current_status, employee_id))
    conn.commit()
    conn.close()

# --- Clocking Functions ---

def get_all_clocking_records():
    conn = get_db_connection()
    records = conn.execute('SELECT * FROM clocking_records').fetchall()
    conn.close()
    return records

def get_records_for_week(employee_id, start_of_week, end_of_week):
    conn = get_db_connection()
    records = conn.execute('''
        SELECT * FROM clocking_records
        WHERE employee_id = ? AND date(clock_in) BETWEEN ? AND ?
    ''', (employee_id, start_of_week, end_of_week)).fetchall()
    conn.close()
    return records

def get_open_clock_in(employee_id):
    conn = get_db_connection()
    record = conn.execute('SELECT * FROM clocking_records WHERE employee_id = ? AND clock_out IS NULL', (employee_id,)).fetchone()
    conn.close()
    return record

def clock_in(employee_id):
    conn = get_db_connection()
    conn.execute('INSERT INTO clocking_records (employee_id, clock_in, work_day) VALUES (?, ?, ?)', (employee_id, datetime.now(), 0))
    conn.commit()
    conn.close()

def clock_out(employee_id, clock_out_time, work_day):
    conn = get_db_connection()
    conn.execute('''
        UPDATE clocking_records
        SET clock_out = ?, work_day = ?
        WHERE employee_id = ? AND clock_out IS NULL
    ''', (clock_out_time, work_day, employee_id))
    conn.commit()
    conn.close()
