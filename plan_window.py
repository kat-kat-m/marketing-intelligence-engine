"""Planning month and per-visitor storage helpers.

The fictional demo workbook is written for November 2026. ``shift_demo_data``
moves every date in it (and month names in its text) so the demo always plans
the current month, keeping the story identical: the sale, launch, signals and
sales history keep the same spacing relative to the planning month.
"""
import calendar
import copy
import os
import re
import shutil
import tempfile
import time
import uuid
from datetime import date, datetime
from pathlib import Path

DEMO_ANCHOR = date(2026, 11, 1)
MONTHS = list(calendar.month_name)[1:]
_DATE_FIELDS = {
    'Products': ['launch_date', 'departure_date'],
    'Sales': ['booking_month'],
    'Campaigns': ['start_date', 'end_date'],
    'Signals': ['observed_date'],
}
_TEXT_FIELDS = {'Campaigns': ['name', 'terms', 'offer'], 'Settings': ['value']}
_MONTH_TEXT = re.compile(r'\b(?:(\d{1,2}) )?(' + '|'.join(MONTHS) + r')\b(?: (\d{4}))?')


def add_months(day, months):
    """Move a date by whole months, clamping to the end of shorter months."""
    total = day.year * 12 + day.month - 1 + months
    year, month = divmod(total, 12)
    month += 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def month_start(today=None):
    return (today or date.today()).replace(day=1)


def month_end(start):
    return start.replace(day=calendar.monthrange(start.year, start.month)[1])


def demo_offset(today=None):
    start = month_start(today)
    return (start.year - DEMO_ANCHOR.year) * 12 + start.month - DEMO_ANCHOR.month


def shift_iso(value, months):
    if not value or months == 0:
        return value
    return add_months(date.fromisoformat(str(value)[:10]), months).isoformat()


def shift_text(text, months):
    """Shift written dates such as '9 November', 'November 2026' or '20 February 2027'."""
    if not isinstance(text, str) or months == 0:
        return text

    def replace(match):
        day, name, year = match.group(1), match.group(2), match.group(3)
        base = date(int(year) if year else DEMO_ANCHOR.year, MONTHS.index(name) + 1, int(day) if day else 1)
        moved = add_months(base, months)
        parts = ([str(moved.day)] if day else []) + [MONTHS[moved.month - 1]] + ([str(moved.year)] if year else [])
        return ' '.join(parts)

    return _MONTH_TEXT.sub(replace, text)


def shift_demo_data(data, months=None):
    """Return a copy of validated demo data moved so it plans the current month."""
    months = demo_offset() if months is None else months
    moved = copy.deepcopy(data)
    for sheet, fields in _DATE_FIELDS.items():
        for row in moved.get(sheet, []):
            for field in fields:
                row[field] = shift_iso(row[field], months)
    for sheet, fields in _TEXT_FIELDS.items():
        for row in moved.get(sheet, []):
            for field in fields:
                row[field] = shift_text(row.get(field), months)
    for row in moved.get('Settings', []):
        if row.get('setting') == 'planning_as_of':
            row['value'] = shift_iso(row['value'], months)
    return moved


def data_window(data):
    """Planning window from the workbook's planning_month setting, else the current month."""
    for row in (data or {}).get('Settings', []):
        if row.get('setting') == 'planning_month':
            try:
                start = datetime.strptime(str(row['value']).strip(), '%B %Y').date()
                return start, month_end(start)
            except ValueError:
                break
    start = month_start()
    return start, month_end(start)


def window_label(start):
    return start.strftime('%B %Y')


# Per-visitor storage -------------------------------------------------------

SESSION_ROOT = Path(tempfile.gettempdir()) / 'mie-sessions'
SESSION_TTL_SECONDS = 6 * 60 * 60


def shared_storage():
    """True when running locally, where one person owns the saved workspace.

    On a hosted demo every visitor gets a private workspace instead. Set
    MIE_PRIVATE_SESSIONS=1 to force private workspaces, or 0 to force shared.
    """
    flag = os.environ.get('MIE_PRIVATE_SESSIONS')
    if flag is not None:
        return flag.strip() in ('0', 'false', 'no')
    # Streamlit Community Cloud runs apps from /mount/src/<repo>.
    return not str(Path(__file__).resolve()).startswith('/mount/src')


def _cleanup_old_sessions():
    if not SESSION_ROOT.exists():
        return
    cutoff = time.time() - SESSION_TTL_SECONDS
    for folder in SESSION_ROOT.iterdir():
        try:
            if folder.is_dir() and folder.stat().st_mtime < cutoff:
                shutil.rmtree(folder, ignore_errors=True)
        except OSError:
            pass


def workspace_path(name, local_root):
    """Database path for a workspace ('demo' or 'company')."""
    filename = {'demo': 'planner.sqlite', 'company': 'company.sqlite'}[name]
    if shared_storage():
        return Path(local_root) / filename
    import streamlit as st
    sid = st.session_state.setdefault('_mie_session_id', uuid.uuid4().hex)
    folder = SESSION_ROOT / sid
    if not folder.exists():
        _cleanup_old_sessions()
        folder.mkdir(parents=True, exist_ok=True)
    os.utime(folder)
    return folder / filename


def reset_workspace(name, local_root):
    """Delete a workspace database so it starts fresh."""
    path = workspace_path(name, local_root)
    try:
        Path(path).unlink()
    except FileNotFoundError:
        pass
