"""SQLite storage: the agent's long-term memory (applications + preferences)."""
import os
import sqlite3
from datetime import date, timedelta

STATUSES = ["Planned", "Applied", "Interview", "Offer", "Rejected"]
ACTIVE = ("Planned", "Applied", "Interview")

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    deadline TEXT,
    status TEXT NOT NULL DEFAULT 'Planned',
    notes TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_app_unique ON applications (lower(company), lower(role));
CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

COLUMNS = "id, company, role, deadline, status, notes"


class DuplicateError(ValueError):
    pass


def clean_text(value, field, max_len=100):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required")
    value = " ".join(value.split())
    if len(value) > max_len:
        raise ValueError(f"{field} is too long (max {max_len} characters)")
    return value


def clean_date(value):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        raise ValueError("deadline must be a real date in YYYY-MM-DD format")


def clean_status(value):
    if value in (None, ""):
        return "Planned"
    for status in STATUSES:
        if status.lower() == str(value).strip().lower():
            return status
    raise ValueError(f"status must be one of: {', '.join(STATUSES)}")


class Database:
    def __init__(self, path=":memory:"):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    # ---------- applications ----------
    def add(self, company, role, deadline=None, status=None, notes=""):
        company = clean_text(company, "company")
        role = clean_text(role, "role")
        deadline = clean_date(deadline)
        status = clean_status(status)
        notes = clean_text(notes, "notes", 300) if notes else ""
        try:
            cur = self.conn.execute(
                "INSERT INTO applications (company, role, deadline, status, notes) VALUES (?,?,?,?,?)",
                (company, role, deadline, status, notes),
            )
            self.conn.commit()
        except sqlite3.IntegrityError:
            raise DuplicateError(f"{role} at {company} is already tracked")
        return self.get(cur.lastrowid)

    def get(self, app_id):
        row = self.conn.execute(f"SELECT {COLUMNS} FROM applications WHERE id=?", (app_id,)).fetchone()
        return dict(row) if row else None

    def list(self, status=None):
        if status:
            status = clean_status(status)
            rows = self.conn.execute(
                f"SELECT {COLUMNS} FROM applications WHERE status=? ORDER BY COALESCE(deadline,'9999'), company",
                (status,),
            )
        else:
            rows = self.conn.execute(
                f"SELECT {COLUMNS} FROM applications ORDER BY COALESCE(deadline,'9999'), company"
            )
        return [dict(r) for r in rows]

    def find(self, company, role=None):
        company = clean_text(company, "company")
        rows = self.conn.execute(
            f"SELECT {COLUMNS} FROM applications WHERE lower(company)=lower(?)", (company,)
        ).fetchall()
        if not rows:
            rows = self.conn.execute(
                f"SELECT {COLUMNS} FROM applications WHERE lower(company) LIKE lower(?)",
                (f"%{company}%",),
            ).fetchall()
        rows = [dict(r) for r in rows]
        if role:
            rows = [r for r in rows if role.strip().lower() in r["role"].lower()]
        return rows

    def update_status(self, app_id, status):
        self.conn.execute("UPDATE applications SET status=? WHERE id=?", (clean_status(status), app_id))
        self.conn.commit()
        return self.get(app_id)

    def delete(self, app_id):
        self.conn.execute("DELETE FROM applications WHERE id=?", (app_id,))
        self.conn.commit()

    def upcoming(self, today, days=7):
        end = (today + timedelta(days=days)).isoformat()
        marks = ",".join("?" * len(ACTIVE))
        upcoming = self.conn.execute(
            f"SELECT {COLUMNS} FROM applications WHERE deadline>=? AND deadline<=? "
            f"AND status IN ({marks}) ORDER BY deadline",
            (today.isoformat(), end, *ACTIVE),
        ).fetchall()
        overdue = self.conn.execute(
            f"SELECT {COLUMNS} FROM applications WHERE deadline<? AND status='Planned' ORDER BY deadline",
            (today.isoformat(),),
        ).fetchall()
        return [dict(r) for r in upcoming], [dict(r) for r in overdue]

    def counts(self):
        rows = self.conn.execute("SELECT status, COUNT(*) AS n FROM applications GROUP BY status").fetchall()
        counts = {s: 0 for s in STATUSES}
        counts.update({r["status"]: r["n"] for r in rows})
        return counts

    # ---------- preferences (long-term memory) ----------
    def set_pref(self, key, value):
        self.conn.execute(
            "INSERT INTO preferences (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self.conn.commit()

    def prefs(self):
        return {r["key"]: r["value"] for r in self.conn.execute("SELECT key, value FROM preferences")}
