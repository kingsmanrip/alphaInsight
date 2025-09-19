import os
import re
import glob
from datetime import datetime
from typing import List, Dict, Optional

import database as db

ATTENDANCE_DIR = os.path.join(os.path.dirname(__file__), 'attendance')


def normalize_date_string(date_str: str) -> str:
    """Normalize various date formats to a standard form for strptime.

    Handles examples like:
    - "Sep 8, 2025 at 8:50 AM"
    - "sept 8, 2025, 8:50 a.m."
    - Handles narrow no-break spaces and non-breaking spaces.
    """
    s = date_str.strip()
    # Normalize space characters
    s = s.replace('\u202f', ' ').replace('\xa0', ' ')
    # Remove " at " bridge (case-insensitive)
    s = re.sub(r"\s+at\s+", " ", s, flags=re.IGNORECASE)
    # Convert localized month variants
    s = re.sub(r"(?i)\bsept\b", "Sep", s)  # e.g., "sept" -> "Sep"
    # Normalize AM/PM variants like 'a.m.', 'p.m.', 'am', 'pm' (with optional dots/spaces)
    s = re.sub(r"(?i)\b([ap])\.?\s*m\.?\b", lambda m: m.group(1).upper() + "M", s)
    # Remove any lingering dot after AM/PM (e.g., 'AM.' -> 'AM')
    s = re.sub(r"\b(AM|PM)\.\b", r"\1", s)
    # If string ends with a period, drop it
    s = s.rstrip('.')
    # Collapse multiple spaces
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_datetime(date_str: str) -> datetime:
    s = normalize_date_string(date_str)
    # Try a few known patterns
    patterns = [
        "%b %d, %Y, %I:%M %p",
        "%b %d, %Y %I:%M %p",
    ]
    last_err = None
    for fmt in patterns:
        try:
            return datetime.strptime(s, fmt)
        except Exception as e:
            last_err = e
    raise ValueError(f"Unrecognized date format: '{date_str}' (normalized: '{s}') | last error: {last_err}")


class Event:
    def __init__(self, kind: str, names: List[str], dt: datetime):
        self.kind = kind  # 'ClockIn' or 'ClockOut'
        self.names = names
        self.dt = dt

    def __repr__(self) -> str:
        return f"Event(kind={self.kind}, names={len(self.names)} people, dt={self.dt})"


def parse_attendance_file(path: str) -> List[Event]:
    events: List[Event] = []
    with open(path, 'r', encoding='utf-8') as f:
        lines = [ln.rstrip('\n') for ln in f]

    current_kind: Optional[str] = None
    collecting: Optional[str] = None  # 'employees' | 'location' | 'date_next' | None
    current_names: List[str] = []
    pending_dt: Optional[datetime] = None

    idx = 0
    while idx < len(lines):
        raw = lines[idx]
        line = raw.strip()

        if line in ("ClockIn-", "ClockOut-"):
            # If we somehow encountered a new event before finishing previous, skip the incomplete one
            current_kind = line.replace('-', '')  # 'ClockIn' or 'ClockOut'
            collecting = None
            current_names = []
            pending_dt = None
            idx += 1
            continue

        if line.lower() == "employee:":
            collecting = 'employees'
            idx += 1
            continue
        if line.lower() == "location:":
            collecting = 'location'
            idx += 1
            continue
        if line.lower() == "date:":
            collecting = 'date_next'
            idx += 1
            continue

        if collecting == 'employees':
            # Keep adding names until we hit a new section marker or blank
            if line == '' or line.lower() in {"location:", "date:"}:
                collecting = None
                continue
            # Filter crew headers etc.
            name = line.strip()
            if not name:
                idx += 1
                continue
            if 'crew' in name.lower():
                idx += 1
                continue
            # Deduplicate within the same event
            if name not in current_names:
                current_names.append(name)
            idx += 1
            continue

        if collecting == 'location':
            # Ignore location lines until next section marker
            if line.lower() in {"employee:", "date:", "clockin-", "clockout-"}:
                collecting = None
                continue
            idx += 1
            continue

        if collecting == 'date_next':
            # The next non-empty line should be the date string
            if line == '':
                idx += 1
                continue
            try:
                pending_dt = parse_datetime(line)
            except Exception as e:
                raise ValueError(f"Failed parsing date in file {path} at line {idx+1}: '{line}' | {e}")
            # Finalize event
            if current_kind is None:
                raise ValueError(f"Found date without event kind in {path} at line {idx+1}")
            events.append(Event(current_kind, current_names[:], pending_dt))
            # Reset
            collecting = None
            current_names = []
            pending_dt = None
            current_kind = None
            idx += 1
            continue

        # Default: advance
        idx += 1

    return events


def load_all_events(attendance_dir: str) -> List[Event]:
    all_paths = sorted(glob.glob(os.path.join(attendance_dir, '*.txt')))
    all_events: List[Event] = []
    for p in all_paths:
        try:
            evs = parse_attendance_file(p)
            all_events.extend(evs)
        except Exception as e:
            print(f"ERROR: Failed to parse '{p}': {e}")
            raise
    # Sort events by datetime; process ClockIn before ClockOut when timestamps are equal
    def sort_key(ev: Event):
        order = 0 if ev.kind == 'ClockIn' else 1
        return (ev.dt, order)
    all_events.sort(key=sort_key)
    return all_events


def compute_work_day(hours: float) -> float:
    if hours >= 8.0:
        return 1.0
    if hours >= 4.0:
        return 0.5
    return 0.0


def import_events_to_db(events: List[Event]) -> None:
    # Ensure DB exists and tables are ready
    db.init_db()

    conn = db.get_db_connection()
    cur = conn.cursor()

    # Preload employee mapping by name
    name_to_id: Dict[str, int] = {}
    for row in cur.execute('SELECT id, name FROM employees').fetchall():
        name_to_id[row['name']] = row['id']

    def get_or_create_employee_id(name: str) -> int:
        if name in name_to_id:
            return name_to_id[name]
        # Not found; create
        new_id = (cur.execute('SELECT MAX(id) FROM employees').fetchone()[0] or 0) + 1
        cur.execute('INSERT INTO employees (id, name, is_manager, pay_rate) VALUES (?, ?, ?, ?)', (new_id, name, 0, 0.0))
        name_to_id[name] = new_id
        return new_id

    # Track open sessions by employee name
    open_sessions: Dict[str, datetime] = {}

    inserted = 0
    skipped_duplicates = 0
    closes_without_open = 0

    for ev in events:
        if ev.kind == 'ClockIn':
            for name in ev.names:
                if name in open_sessions:
                    # Already open; keep the earliest start and skip overriding
                    # Optionally, could log this occurrence
                    continue
                open_sessions[name] = ev.dt
        else:  # ClockOut
            for name in ev.names:
                if name not in open_sessions:
                    closes_without_open += 1
                    continue
                start_dt = open_sessions.pop(name)
                end_dt = ev.dt
                if end_dt <= start_dt:
                    # Ignore non-sensical close before open
                    continue
                hours = (end_dt - start_dt).total_seconds() / 3600.0
                work_day = compute_work_day(hours)

                emp_id = get_or_create_employee_id(name)
                # Dedup: skip if there's already a record with same employee and clock_in time
                existing = cur.execute('SELECT id FROM clocking_records WHERE employee_id = ? AND clock_in = ?', (emp_id, start_dt)).fetchone()
                if existing:
                    skipped_duplicates += 1
                    continue
                cur.execute(
                    'INSERT INTO clocking_records (employee_id, clock_in, clock_out, work_day) VALUES (?, ?, ?, ?)',
                    (emp_id, start_dt, end_dt, work_day)
                )
                inserted += 1

    conn.commit()
    conn.close()

    # Report
    print(f"Imported events complete: {inserted} records inserted, {skipped_duplicates} duplicates skipped, {closes_without_open} ClockOuts without open session.")
    if open_sessions:
        print(f"WARNING: {len(open_sessions)} open sessions remain without a closing ClockOut event. They were left open and not inserted.")


if __name__ == '__main__':
    if not os.path.isdir(ATTENDANCE_DIR):
        raise SystemExit(f"Attendance directory not found: {ATTENDANCE_DIR}")
    events = load_all_events(ATTENDANCE_DIR)
    print(f"Parsed {len(events)} events from attendance files.")
    import_events_to_db(events)
