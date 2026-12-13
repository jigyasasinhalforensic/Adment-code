import shutil
import sqlite3
from datetime import datetime, date
from pathlib import Path
from typing import Optional

# Where Adment stores your private local database and daily backups
DATA_DIR = Path(__file__).resolve().parent / "data"
BACKUP_DIR = DATA_DIR / "backups"
DB_PATH = DATA_DIR / "adment.db"


def get_local_today() -> date:
    """Reads your computer's actual local date (never UTC)."""
    return datetime.now().date()


def get_connection() -> sqlite3.Connection:
    """Opens a safe connection to the SQLite database file."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """Creates Adment's storage tables if they don't exist yet."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS work (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                work_group TEXT NOT NULL,
                category TEXT NOT NULL,
                subject TEXT,
                description TEXT,
                date_assigned TEXT NOT NULL,
                submission_date TEXT NOT NULL,
                total_units INTEGER NOT NULL DEFAULT 1,
                completed_units INTEGER NOT NULL DEFAULT 0,
                unit_label TEXT NOT NULL DEFAULT 'units',
                workload_weight REAL NOT NULL DEFAULT 1.0,
                min_requirements TEXT,
                materials_required TEXT,
                instructions TEXT,
                status TEXT NOT NULL DEFAULT 'active',
                completed_on TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daily_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                work_id INTEGER NOT NULL,
                scheduled_date TEXT NOT NULL,
                planned_units INTEGER NOT NULL,
                completed_units INTEGER NOT NULL DEFAULT 0,
                is_completed INTEGER NOT NULL DEFAULT 0,
                UNIQUE(work_id, scheduled_date),
                FOREIGN KEY (work_id) REFERENCES work(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS off_days (
                off_date TEXT PRIMARY KEY,
                reason TEXT
            );

            CREATE TABLE IF NOT EXISTS academic_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                work_id INTEGER,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                subject TEXT,
                date_assigned TEXT NOT NULL,
                original_deadline TEXT NOT NULL,
                final_completion_date TEXT NOT NULL,
                total_units INTEGER NOT NULL,
                unit_label TEXT NOT NULL,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            INSERT OR IGNORE INTO app_settings (key, value) VALUES ('morning_reminder', '12:00');
            INSERT OR IGNORE INTO app_settings (key, value) VALUES ('evening_reminder', '20:00');
            INSERT OR IGNORE INTO app_settings (key, value) VALUES ('reminders_enabled', '1');
        """)
    auto_backup_if_needed()


def auto_backup_if_needed() -> None:
    """Saves one automatic backup per day inside data/backups/."""
    if not DB_PATH.exists():
        return
    today_str = get_local_today().strftime("%Y-%m-%d")
    backup_file = BACKUP_DIR / f"adment_backup_{today_str}.db"
    if not backup_file.exists():
        shutil.copy2(DB_PATH, backup_file)


def create_manual_backup() -> Path:
    """Creates an instant backup whenever you click Backup in Settings."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dest = BACKUP_DIR / f"adment_manual_{stamp}.db"
    shutil.copy2(DB_PATH, dest)
    return dest


# ---------------- OFF-DAYS ----------------

def get_off_days() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT off_date, reason FROM off_days ORDER BY off_date ASC").fetchall()
        return [dict(r) for r in rows]


def toggle_off_day(target_date: str, reason: str = "Personal / Off Day") -> bool:
    with get_connection() as conn:
        existing = conn.execute("SELECT 1 FROM off_days WHERE off_date = ?", (target_date,)).fetchone()
        if existing:
            conn.execute("DELETE FROM off_days WHERE off_date = ?", (target_date,))
            return False
        conn.execute("INSERT INTO off_days (off_date, reason) VALUES (?, ?)", (target_date, reason))
        return True


# ---------------- WORK CRUD (Add, Edit, Delete, Read) ----------------

def add_work_item(data: dict) -> int:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cur = conn.execute("""
            INSERT INTO work (
                title, work_group, category, subject, description,
                date_assigned, submission_date, total_units, completed_units,
                unit_label, workload_weight, min_requirements,
                materials_required, instructions, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, 'active', ?)
        """, (
            data["title"].strip(),
            data["work_group"],
            data["category"],
            (data.get("subject") or "").strip() or None,
            (data.get("description") or "").strip() or None,
            data["date_assigned"],
            data["submission_date"],
            max(1, int(data["total_units"])),
            data.get("unit_label", "units"),
            float(data.get("workload_weight", 1.0)),
            (data.get("min_requirements") or "").strip() or None,
            (data.get("materials_required") or "").strip() or None,
            (data.get("instructions") or "").strip() or None,
            now_str,
        ))
        return cur.lastrowid


def update_work_item(work_id: int, data: dict) -> None:
    with get_connection() as conn:
        row = conn.execute("SELECT completed_units FROM work WHERE id = ?", (work_id,)).fetchone()
        if not row:
            return
        new_total = max(1, int(data["total_units"]))
        clamped_completed = min(row["completed_units"], new_total)
        conn.execute("""
            UPDATE work SET
                title = ?, work_group = ?, category = ?, subject = ?,
                description = ?, date_assigned = ?, submission_date = ?,
                total_units = ?, completed_units = ?, unit_label = ?,
                workload_weight = ?, min_requirements = ?,
                materials_required = ?, instructions = ?
            WHERE id = ?
        """, (
            data["title"].strip(),
            data["work_group"],
            data["category"],
            (data.get("subject") or "").strip() or None,
            (data.get("description") or "").strip() or None,
            data["date_assigned"],
            data["submission_date"],
            new_total,
            clamped_completed,
            data.get("unit_label", "units"),
            float(data.get("workload_weight", 1.0)),
            (data.get("min_requirements") or "").strip() or None,
            (data.get("materials_required") or "").strip() or None,
            (data.get("instructions") or "").strip() or None,
            work_id,
        ))


def delete_work_item(work_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM work WHERE id = ?", (work_id,))


def get_active_work() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM work
            WHERE status = 'active'
            ORDER BY submission_date ASC, id ASC
        """).fetchall()
        return [dict(r) for r in rows]


def get_work_by_id(work_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM work WHERE id = ?", (work_id,)).fetchone()
        return dict(row) if row else None


def get_academic_records() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM academic_records
            ORDER BY final_completion_date DESC, id DESC
        """).fetchall()
        return [dict(r) for r in rows]


def get_today_tasks(today_str: Optional[str] = None) -> list[dict]:
    target = today_str or get_local_today().strftime("%Y-%m-%d")
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                dt.id AS daily_id,
                dt.work_id,
                dt.scheduled_date,
                dt.planned_units,
                dt.completed_units AS daily_completed,
                dt.is_completed,
                w.title,
                w.category,
                w.subject,
                w.submission_date,
                w.total_units,
                w.completed_units AS parent_completed,
                w.unit_label,
                w.workload_weight
            FROM daily_tasks dt
            JOIN work w ON w.id = dt.work_id
            WHERE dt.scheduled_date = ? AND w.status = 'active'
            ORDER BY w.submission_date ASC, w.workload_weight DESC, dt.id ASC
        """, (target,)).fetchall()
        return [dict(r) for r in rows]


# ---------------- APP SETTINGS (REMINDER TIMES & FLAGS) ----------------

def get_setting(key: str, default: str = "") -> str:
    with get_connection() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO app_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """, (key, str(value)))