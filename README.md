# Employee Clock-In System

This is a comprehensive, yet easy-to-use web-based application for managing employees and tracking their work hours. It provides a secure admin dashboard with features for employee management, attendance tracking, and reporting.

## Features

- **Secure Admin Dashboard**: Access to the application is protected by a PIN-based login system.
- **Weekly Payroll Sheet**: The main dashboard displays a clear, weekly payroll grid. It shows employees, their daily work points, and a weekly total, making payroll processing simple and efficient.
- **Employee Management**: While the main view is the payroll sheet, the underlying system still supports a full list of employees with manager status.
- **Dynamic Week Navigation**: Easily navigate between different weeks using a simple dropdown menu.
- **Automatic Workday Calculation**: The system automatically calculates and awards work units based on the hours worked:
  - **1 point** for a full day (8 or more hours)
  - **0.5 points** for a half day (4 to 8 hours)
- **Landscape PDF Export**: Export the weekly payroll sheet to a professional, landscape-oriented PDF report with a single click.
- **Professional UI/UX**: The entire application has been redesigned with a modern, clean, and professional user interface for an enhanced user experience.

## Technology Stack

- **Backend**: Flask (a Python web framework)
- **Frontend**: HTML, CSS (no JavaScript frameworks for simplicity)
- **PDF Generation**: fpdf2
- **UI/UX**: A custom-designed, modern interface with a professional color palette and typography.

## Setup and Usage

### Local Development

1.  **Install Dependencies**: Make sure you have Python 3 installed. Then, open a terminal in the project directory and run:

    ```bash
    pip3 install -r requirements.txt
    ```

2.  **Import Existing Attendance Data (Optional)**: If you have attendance text files under the `attendance/` directory, you can import them into the database by running:

    ```bash
    python3 import_attendance.py
    ```

    Notes:
    - The importer creates employees automatically if they don't exist.
    - It pairs ClockIn/ClockOut events and computes work units (1, 0.5, 0) based on hours.
    - It is safe to re-run; duplicates are skipped based on the exact `clock_in` timestamp per employee.

3.  **Run the Application for Development**:

    ```bash
    python3 app.py
    ```

4.  **Access the Development Application**: Open your web browser and go to `http://127.0.0.1:5000`. You will be prompted to enter the admin PIN (`125690`) to access the dashboard.

### Production Deployment

This application is currently deployed in production at [https://alphainsight.site](https://alphainsight.site)

For detailed information about the production deployment including server configuration, directory structure, and maintenance procedures, please see the [DEPLOYMENT.md](DEPLOYMENT.md) document.

**Production Environment:**
- Web Server: Nginx with SSL/TLS encryption
- Application Server: Gunicorn with systemd service management
- 24/7 availability with automatic restart capabilities
- Secure HTTPS access

## Importing Attendance Data

Place your exported attendance `.txt` files in the `attendance/` directory, then run:

```bash
python3 import_attendance.py
```

What the importer does:
- Parses mixed date formats like `Sept 8, 2025, 7:15 a.m.` and `Sep 8, 2025 at 7:15 AM`.
- Creates missing employees automatically.
- Inserts a `clocking_records` row per employee for each ClockIn/ClockOut pair and computes `work_day`.
- Skips exact duplicates (same employee and `clock_in`).
- If a ClockOut appears without a prior ClockIn (or vice versa), the unmatched event is skipped.

## Data Storage

This application now uses a **SQLite database** (`attendance.db`) to permanently store all employee and clocking records. The data will persist even if the application is restarted.

## Troubleshooting

- **Port 5000 is already in use**
  - Option 1: run on a different port with the Flask CLI:
    ```bash
    python3 -m flask -A app run -p 5001
    ```
  - Option 2: run the script directly on another port (no auto-reload):
    ```bash
    python3 -c "import app; app.app.run(debug=True, port=5001, use_reloader=False)"
    ```
- **'flask' command not found**
  - Use the module form via Python: `python3 -m flask -A app run` instead of `flask run`.
- **Login PIN**
  - The default admin PIN is `125690` (see `app.py`).

## Data Import Tips

- Place `.txt` exports in the `attendance/` directory.
- Supported date formats include examples like `Sept 8, 2025, 7:15 a.m.` and `Sep 8, 2025 at 7:15 AM`.
- The importer pairs `ClockIn-` and `ClockOut-` events for each employee, computes work units, and inserts rows into `clocking_records`.
- Re-running the importer is safe; duplicates are skipped using the exact `clock_in` timestamp per employee.
- If a `ClockOut` appears without a prior `ClockIn` (or vice versa), the unmatched event is skipped and reported in the console.

## Backups

Before importing or making large changes, back up the database:

```bash
cp attendance.db "attendance.backup.$(date +%Y%m%d_%H%M%S).db"
```

## Security Notes

### Current Production Setup
- The application is secured with HTTPS using Let's Encrypt SSL certificates
- Strict Transport Security (HSTS) headers are enabled
- X-Content-Type-Options headers are set to prevent MIME type sniffing

### Future Security Enhancements
- Consider moving secrets from hardcoded values in `app.py` to environment variables:
  - Use environment variables for `ADMIN_PIN` and `app.secret_key`
  - Implement regular rotation of the Flask secret key
- Consider implementing rate limiting for login attempts
- Add IP-based access restrictions for admin functionality if needed

## Database Schema

- `employees`
  - `id` INTEGER PRIMARY KEY
  - `name` TEXT NOT NULL
  - `is_manager` BOOLEAN NOT NULL DEFAULT 0
  - `pay_rate` REAL NOT NULL DEFAULT 0
- `clocking_records`
  - `id` INTEGER PRIMARY KEY AUTOINCREMENT
  - `employee_id` INTEGER NOT NULL (FK to `employees.id`)
  - `clock_in` TIMESTAMP NOT NULL
  - `clock_out` TIMESTAMP
  - `work_day` REAL
