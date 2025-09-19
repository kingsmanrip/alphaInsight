# -----------------------------------------------------------------------------
# Imports
# -----------------------------------------------------------------------------

from flask import Flask, render_template, request, redirect, url_for, session, make_response
from fpdf import FPDF
from datetime import datetime, timedelta
import database as db

# -----------------------------------------------------------------------------
# App Configuration
# -----------------------------------------------------------------------------

app = Flask(__name__)
app.secret_key = 'your_secret_key'  
ADMIN_PIN = '125690'

@app.before_first_request
def initialize_database():
    db.init_db()

# -----------------------------------------------------------------------------
# Authentication Routes
# -----------------------------------------------------------------------------

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles the admin login process."""
    if request.method == 'POST':
        pin = request.form.get('pin')
        if pin == ADMIN_PIN:
            session['logged_in'] = True
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid PIN')
    return render_template('login.html')

# -----------------------------------------------------------------------------
# Main Application Routes
# -----------------------------------------------------------------------------

@app.route('/')
def dashboard():
    """Displays the main dashboard with employee and attendance information."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    selected_week_str = request.args.get('week')
    all_records = db.get_all_clocking_records()
    
    weeks = sorted(list(set(r['clock_in'].strftime('%Y-W%W') for r in all_records)), reverse=True)
    
    if not selected_week_str and weeks:
        selected_week_str = weeks[0]

    if selected_week_str:
        year, week_num = map(int, selected_week_str.split('-W'))
        start_of_week = datetime.strptime(f'{year}-W{week_num}-1', '%Y-W%W-%w').date()
        end_of_week = start_of_week + timedelta(days=6)
    else:
        today = datetime.today().date()
        start_of_week = today - timedelta(days=today.weekday())
        end_of_week = start_of_week + timedelta(days=6)

    employees = db.get_all_employees()
    payroll_data = []
    for emp in employees:
        employee_row = {
            'id': emp['id'],
            'name': emp['name'],
            'pay_rate': emp['pay_rate'],
            'days': {i: 0 for i in range(7)},
            'total': 0
        }

        employee_records = db.get_records_for_week(emp['id'], start_of_week, end_of_week)

        for record in employee_records:
            day_of_week = record['clock_in'].weekday()
            employee_row['days'][day_of_week] += record['work_day']

        employee_row['total'] = sum(employee_row['days'].values())
        payroll_data.append(employee_row)

    week_dates = [start_of_week + timedelta(days=i) for i in range(7)]

    return render_template('dashboard.html',
                           payroll_data=payroll_data,
                           week_dates=week_dates,
                           weeks=weeks,
                           selected_week=selected_week_str,
                           start_of_week=start_of_week,
                           end_of_week=end_of_week)

@app.route('/manage_employees')
def manage_employees():
    """Displays the employee management page."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    employees_with_status = []
    for emp in db.get_all_employees():
        employees_with_status.append({
            **emp,
            'is_clocked_in': db.get_open_clock_in(emp['id']) is not None
        })

    return render_template('manage_employees.html', employees=employees_with_status)

@app.route('/add_employee', methods=['POST'])
def add_employee():
    """Adds a new employee to the database."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    employee_name = request.form.get('name')
    if employee_name:
        db.add_employee(employee_name)
    return redirect(url_for('dashboard'))

@app.route('/remove_employee/<int:employee_id>')
def remove_employee(employee_id):
    """Removes an employee from the database."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    db.remove_employee(employee_id)
    return redirect(url_for('dashboard'))

@app.route('/clock_in/<int:employee_id>')
def clock_in(employee_id):
    """Creates a new clock-in record for an employee."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    if db.get_open_clock_in(employee_id) is None:
        db.clock_in(employee_id)

    return redirect(url_for('dashboard'))

@app.route('/clock_out/<int:employee_id>')
def clock_out(employee_id):
    """Clocks out an employee and calculates their workday."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    open_record = db.get_open_clock_in(employee_id)
    if open_record:
        clock_out_time = datetime.now()
        duration = clock_out_time - open_record['clock_in']
        hours = duration.total_seconds() / 3600
        if hours >= 8:
            work_day = 1
        elif hours >= 4:
            work_day = 0.5
        else:
            work_day = 0
        
        db.clock_out(employee_id, clock_out_time, work_day)
            
    return redirect(url_for('dashboard'))

@app.route('/toggle_manager/<int:employee_id>')
def toggle_manager(employee_id):
    """Toggles the manager status of an employee."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    db.toggle_manager_status(employee_id)
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    """Logs the admin out by clearing the session."""
    session.pop('logged_in', None)
    return redirect(url_for('login'))

@app.route('/export_pdf')
def export_pdf():
    """Generates and serves a PDF report of the weekly payroll sheet."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    selected_week_str = request.args.get('week')
    all_records = db.get_all_clocking_records()
    weeks = sorted(list(set(r['clock_in'].strftime('%Y-W%W') for r in all_records)), reverse=True)
    if not selected_week_str and weeks:
        selected_week_str = weeks[0]

    if selected_week_str:
        year, week_num = map(int, selected_week_str.split('-W'))
        start_of_week = datetime.strptime(f'{year}-W{week_num}-1', '%Y-W%W-%w').date()
        end_of_week = start_of_week + timedelta(days=6)
    else:
        today = datetime.today().date()
        start_of_week = today - timedelta(days=today.weekday())
        end_of_week = start_of_week + timedelta(days=6)

    employees = db.get_all_employees()
    payroll_data = []
    for emp in employees:
        employee_row = {
            'id': emp['id'],
            'name': emp['name'],
            'pay_rate': emp['pay_rate'],
            'days': {i: 0 for i in range(7)},
            'total': 0
        }
        employee_records = db.get_records_for_week(emp['id'], start_of_week, end_of_week)
        for record in employee_records:
            day_of_week = record['clock_in'].weekday()
            employee_row['days'][day_of_week] += record['work_day']
        employee_row['total'] = sum(employee_row['days'].values())
        payroll_data.append(employee_row)

    week_dates = [start_of_week + timedelta(days=i) for i in range(7)]

    pdf = FPDF(orientation='L', unit='mm', format='A4')
    pdf.add_page()
    
    pdf.set_font('Arial', 'B', 16)
    pdf.cell(0, 10, f'Payroll Sheet - Week {selected_week_str}', 0, 1, 'C')
    pdf.cell(0, 10, f'From: {start_of_week.strftime("%B %d, %Y")} To: {end_of_week.strftime("%B %d, %Y")}', 0, 1, 'C')
    pdf.ln(10)

    pdf.set_font('Arial', 'B', 9)
    pdf.cell(40, 10, 'Employee', 1, 0, 'C')
    for date in week_dates:
        pdf.cell(25, 5, date.strftime('%A'), 1, 0, 'C')
    pdf.cell(25, 10, 'Total', 1, 1, 'C')

    pdf.set_xy(50, pdf.get_y() - 5)
    for date in week_dates:
        pdf.cell(25, 5, date.strftime('%m/%d'), 1, 0, 'C')
    pdf.ln(5)

    pdf.set_font('Arial', '', 9)
    for employee in payroll_data:
        pdf.cell(40, 10, employee['name'], 1, 0)
        for i in range(7):
            work_day = employee['days'][i]
            pdf.cell(25, 10, str(work_day) if work_day > 0 else '', 1, 0, 'C')
        pdf.cell(25, 10, str(employee['total']), 1, 1, 'C')

    response = make_response(pdf.output())
    response.headers['Content-Type'] = 'application/pdf'
    filename = f'payroll_sheet_{selected_week_str}.pdf'
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    return response

# -----------------------------------------------------------------------------
# Main Entry Point
# -----------------------------------------------------------------------------

if __name__ == '__main__':
    app.run(debug=True)
