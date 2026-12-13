import shutil
import sqlite3
from datetime import datetime, date
from pathlib import Path
from typing import Optional

# Where Adment stores your private local database, attachments, and daily backups
DATA_DIR = Path(__file__).resolve().parent / "data"
BACKUP_DIR = DATA_DIR / "backups"
ATTACHMENTS_DIR = DATA_DIR / "attachments"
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
    ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)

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

            -- STAGE 3 TABLES: Subjects, Syllabus, Practicals & Timetable
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                code TEXT,
                professor TEXT,
                credits INTEGER DEFAULT 4
            );

            CREATE TABLE IF NOT EXISTS syllabus_topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER NOT NULL,
                unit_name TEXT NOT NULL,
                topic_title TEXT NOT NULL,
                is_studied INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS practical_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_name TEXT NOT NULL,
                exp_number TEXT NOT NULL,
                aim TEXT NOT NULL,
                date_performed TEXT,
                record_status TEXT NOT NULL DEFAULT 'Pending Writing',
                viva_ready INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS timetable (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day_of_week TEXT NOT NULL,
                time_slot TEXT NOT NULL,
                subject_name TEXT NOT NULL,
                slot_type TEXT NOT NULL DEFAULT 'Lecture',
                room TEXT
            );

            -- STAGE 4 TABLES: Stationery Inventory, To Buy List & File Library
            CREATE TABLE IF NOT EXISTS stationery_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_name TEXT NOT NULL UNIQUE,
                quantity INTEGER NOT NULL DEFAULT 0,
                unit TEXT NOT NULL DEFAULT 'pcs',
                low_threshold INTEGER NOT NULL DEFAULT 2
            );

            CREATE TABLE IF NOT EXISTS shopping_list (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_name TEXT NOT NULL,
                quantity_needed TEXT NOT NULL DEFAULT '1',
                category TEXT NOT NULL DEFAULT 'Stationery',
                is_bought INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS file_library (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                subject_tag TEXT,
                file_path TEXT NOT NULL,
                added_on TEXT NOT NULL
            );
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


# ---------------- WORK CRUD ----------------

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


# ---------------- APP SETTINGS ----------------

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


# ---------------- STAGE 3: SUBJECTS & SYLLABUS ----------------

def add_subject(name: str, code: str = "", professor: str = "", credits: int = 4) -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO subjects (name, code, professor, credits)
            VALUES (?, ?, ?, ?)
        """, (name.strip(), code.strip(), professor.strip(), int(credits)))


def get_subjects() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM subjects ORDER BY name ASC").fetchall()
        return [dict(r) for r in rows]


def delete_subject(subject_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))


def add_syllabus_topic(subject_id: int, unit_name: str, topic_title: str) -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO syllabus_topics (subject_id, unit_name, topic_title, is_studied)
            VALUES (?, ?, ?, 0)
        """, (subject_id, unit_name.strip() or "Unit 1", topic_title.strip()))


def get_syllabus_topics(subject_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM syllabus_topics
            WHERE subject_id = ?
            ORDER BY unit_name ASC, id ASC
        """, (subject_id,)).fetchall()
        return [dict(r) for r in rows]


def toggle_syllabus_topic(topic_id: int, is_studied: bool) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE syllabus_topics SET is_studied = ? WHERE id = ?",
            (1 if is_studied else 0, topic_id)
        )


def delete_syllabus_topic(topic_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM syllabus_topics WHERE id = ?", (topic_id,))


# ---------------- STAGE 3: PRACTICAL / LAB RECORDS ----------------

def add_practical_record(
    subject_name: str, exp_number: str, aim: str,
    date_performed: str = "", record_status: str = "Pending Writing"
) -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO practical_records (subject_name, exp_number, aim, date_performed, record_status, viva_ready)
            VALUES (?, ?, ?, ?, ?, 0)
        """, (subject_name.strip(), exp_number.strip(), aim.strip(), date_performed.strip(), record_status))


def get_practical_records() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM practical_records
            ORDER BY subject_name ASC, id ASC
        """).fetchall()
        return [dict(r) for r in rows]


def update_practical_status(rec_id: int, new_status: str, viva_ready: bool) -> None:
    with get_connection() as conn:
        conn.execute("""
            UPDATE practical_records
            SET record_status = ?, viva_ready = ?
            WHERE id = ?
        """, (new_status, 1 if viva_ready else 0, rec_id))


def delete_practical_record(rec_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM practical_records WHERE id = ?", (rec_id,))


# ---------------- STAGE 3: WEEKLY TIMETABLE ----------------

def add_timetable_slot(day_of_week: str, time_slot: str, subject_name: str, slot_type: str = "Lecture", room: str = "") -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO timetable (day_of_week, time_slot, subject_name, slot_type, room)
            VALUES (?, ?, ?, ?, ?)
        """, (day_of_week, time_slot.strip(), subject_name.strip(), slot_type, room.strip()))


def get_timetable_slots(day_of_week: Optional[str] = None) -> list[dict]:
    with get_connection() as conn:
        if day_of_week:
            rows = conn.execute("""
                SELECT * FROM timetable WHERE day_of_week = ? ORDER BY time_slot ASC, id ASC
            """, (day_of_week,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM timetable ORDER BY time_slot ASC, id ASC").fetchall()
        return [dict(r) for r in rows]


def delete_timetable_slot(slot_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM timetable WHERE id = ?", (slot_id,))


# ---------------- STAGE 4: STATIONERY & TO BUY LIST ----------------

def upsert_stationery_item(item_name: str, quantity: int, unit: str = "pcs", low_threshold: int = 2) -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO stationery_items (item_name, quantity, unit, low_threshold)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(item_name) DO UPDATE SET
                quantity = excluded.quantity,
                unit = excluded.unit,
                low_threshold = excluded.low_threshold
        """, (item_name.strip(), max(0, int(quantity)), unit.strip() or "pcs", max(0, int(low_threshold))))


def get_stationery_items() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM stationery_items ORDER BY item_name ASC").fetchall()
        return [dict(r) for r in rows]


def update_stationery_qty(item_id: int, new_qty: int) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE stationery_items SET quantity = ? WHERE id = ?", (max(0, int(new_qty)), item_id))


def delete_stationery_item(item_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM stationery_items WHERE id = ?", (item_id,))


def add_shopping_item(item_name: str, quantity_needed: str = "1", category: str = "Stationery") -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO shopping_list (item_name, quantity_needed, category, is_bought)
            VALUES (?, ?, ?, 0)
        """, (item_name.strip(), quantity_needed.strip() or "1", category))


def get_shopping_items() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM shopping_list ORDER BY is_bought ASC, id DESC").fetchall()
        return [dict(r) for r in rows]


def toggle_shopping_item(item_id: int, is_bought: bool) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE shopping_list SET is_bought = ? WHERE id = ?", (1 if is_bought else 0, item_id))


def delete_shopping_item(item_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM shopping_list WHERE id = ?", (item_id,))


# ---------------- STAGE 4: FILE & IMAGE LIBRARY ----------------

def add_library_file(title: str, subject_tag: str, source_file_path: str) -> Path:
    """Copies the selected file into data/attachments/ and logs it in SQLite."""
    ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)
    src = Path(source_file_path)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = ATTACHMENTS_DIR / f"{stamp}_{src.name}"
    shutil.copy2(src, dest)

    today_str = get_local_today().strftime("%Y-%m-%d")
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO file_library (title, subject_tag, file_path, added_on)
            VALUES (?, ?, ?, ?)
        """, (title.strip() or src.stem, subject_tag.strip() or "General", str(dest), today_str))
    return dest


def get_library_files() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM file_library ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def delete_library_file(file_id: int) -> None:
    with get_connection() as conn:
        row = conn.execute("SELECT file_path FROM file_library WHERE id = ?", (file_id,)).fetchone()
        if row:
            p = Path(row["file_path"])
            if p.exists():
                p.unlink(missing_ok=True)
        conn.execute("DELETE FROM file_library WHERE id = ?", (file_id,))