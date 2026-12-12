from datetime import datetime, date, timedelta
from database import get_connection, get_local_today

# Every category from your master specification with its default unit and effort weight
CATEGORY_CONFIG = {
    # Academic Work
    "Homework":             {"group": "Academic", "unit": "questions/pages", "weight": 1.0},
    "Assignment":           {"group": "Academic", "unit": "pages",           "weight": 1.2},
    "Practical Record":     {"group": "Academic", "unit": "pages",           "weight": 1.3},
    "Practical/Lab":        {"group": "Academic", "unit": "experiments",     "weight": 1.4},
    "Lab Work":             {"group": "Academic", "unit": "tasks",           "weight": 1.3},
    "Presentation":         {"group": "Academic", "unit": "slides",          "weight": 1.3},
    "Project":              {"group": "Academic", "unit": "milestones",      "weight": 1.5},
    "Seminar":              {"group": "Academic", "unit": "sections",        "weight": 1.3},
    "Viva Preparation":     {"group": "Academic", "unit": "topics",          "weight": 1.2},
    "Class Test (CT)":      {"group": "Academic", "unit": "topics",          "weight": 1.4},
    "Quiz":                 {"group": "Academic", "unit": "topics",          "weight": 1.1},
    "Revision":             {"group": "Academic", "unit": "units",           "weight": 1.1},
    "Research Work":        {"group": "Academic", "unit": "sections",        "weight": 1.5},
    "Case Study":           {"group": "Academic", "unit": "sections",        "weight": 1.4},
    "Report":               {"group": "Academic", "unit": "pages",           "weight": 1.3},
    "Journal/Record":       {"group": "Academic", "unit": "pages",           "weight": 1.2},
    "Poster/Chart":         {"group": "Academic", "unit": "sections",        "weight": 1.2},
    "Model":                {"group": "Academic", "unit": "steps",           "weight": 1.5},
    "Group Work":           {"group": "Academic", "unit": "tasks",           "weight": 1.2},
    # Non-Academic College Work
    "Form/Registration":    {"group": "Non-Academic", "unit": "steps",       "weight": 0.8},
    "Submission":           {"group": "Non-Academic", "unit": "items",       "weight": 0.9},
    "College Event":        {"group": "Non-Academic", "unit": "tasks",       "weight": 1.0},
    "Competition":          {"group": "Non-Academic", "unit": "tasks",       "weight": 1.3},
    "College Notice/Task":  {"group": "Non-Academic", "unit": "tasks",       "weight": 0.8},
    "Internship Work":      {"group": "Non-Academic", "unit": "tasks",       "weight": 1.3},
    "Department Work":      {"group": "Non-Academic", "unit": "tasks",       "weight": 1.0},
    "Other College Work":   {"group": "Non-Academic", "unit": "tasks",       "weight": 1.0},
}


def _parse_date(d_str: str) -> date:
    return datetime.strptime(d_str, "%Y-%m-%d").date()


def _get_available_days(start_day: date, submission_day: date, off_dates: set[date]) -> list[date]:
    """
    Protects 1 full buffer day before submission_day.
    Example: Submission = 20th -> Buffer = 19th -> Target finish = 18th.
    If assigned too late for a buffer day, prioritizes finishing by submission_day.
    """
    if submission_day <= start_day:
        return [start_day]

    buffer_protected_end = submission_day - timedelta(days=2)

    if buffer_protected_end >= start_day:
        candidate_end = buffer_protected_end
    else:
        one_before = submission_day - timedelta(days=1)
        candidate_end = one_before if one_before >= start_day else submission_day

    days = []
    curr = start_day
    while curr <= candidate_end:
        if curr not in off_dates:
            days.append(curr)
        curr += timedelta(days=1)

    # Fallback if all buffer-protected days were marked as off-days
    if not days:
        curr = start_day
        while curr <= submission_day:
            if curr not in off_dates:
                days.append(curr)
            curr += timedelta(days=1)

    if not days:
        days = [start_day]

    return days


def rebuild_schedule() -> None:
    """
    Recalculates daily goals from today onward for all active tasks:
    - Keeps any work you already completed today
    - Protects buffer days and skips off-days
    - Balances workload across overlapping assignments
    - Automatically redistributes missed goals from earlier days
    """
    today = get_local_today()
    today_str = today.strftime("%Y-%m-%d")

    with get_connection() as conn:
        off_rows = conn.execute("SELECT off_date FROM off_days").fetchall()
        off_dates = {_parse_date(r["off_date"]) for r in off_rows}

        # Remember what you already completed today before rebuilding
        today_progress_rows = conn.execute("""
            SELECT work_id, completed_units, is_completed
            FROM daily_tasks
            WHERE scheduled_date = ?
        """, (today_str,)).fetchall()
        today_progress = {
            r["work_id"]: (r["completed_units"], r["is_completed"])
            for r in today_progress_rows
        }

        # Clear uncompleted/future slices from today onward so we can rebuild cleanly
        conn.execute("DELETE FROM daily_tasks WHERE scheduled_date >= ?", (today_str,))

        active_works = conn.execute("""
            SELECT * FROM work
            WHERE status = 'active'
            ORDER BY submission_date ASC, workload_weight DESC, id ASC
        """).fetchall()

        daily_load_map: dict[date, float] = {}

        for w in active_works:
            work_id = w["id"]
            total_units = w["total_units"]
            parent_completed = w["completed_units"]
            remaining_units = max(0, total_units - parent_completed)

            today_done, today_marked_done = today_progress.get(work_id, (0, 0))

            if remaining_units == 0 and today_done == 0:
                continue

            sub_day = _parse_date(w["submission_date"])
            assigned_day = _parse_date(w["date_assigned"])
            start_day = max(today, assigned_day)

            avail_days = _get_available_days(start_day, sub_day, off_dates)

            if remaining_units == 0 and today_done > 0:
                conn.execute("""
                    INSERT INTO daily_tasks (work_id, scheduled_date, planned_units, completed_units, is_completed)
                    VALUES (?, ?, ?, ?, 1)
                """, (work_id, today_str, today_done, today_done))
                continue

            # If today's portion was explicitly checked done, place remaining units on future days
            if today_marked_done and len(avail_days) > 1 and avail_days[0] == today:
                future_days = avail_days[1:]
                allocations = _distribute_units(remaining_units, future_days, w["workload_weight"], daily_load_map)
                if today_done > 0:
                    conn.execute("""
                        INSERT INTO daily_tasks (work_id, scheduled_date, planned_units, completed_units, is_completed)
                        VALUES (?, ?, ?, ?, 1)
                    """, (work_id, today_str, today_done, today_done))
                for d, units in allocations.items():
                    if units > 0:
                        conn.execute("""
                            INSERT INTO daily_tasks (work_id, scheduled_date, planned_units, completed_units, is_completed)
                            VALUES (?, ?, ?, 0, 0)
                        """, (work_id, d.strftime("%Y-%m-%d"), units))
            else:
                distributable = remaining_units + (today_done if start_day == today else 0)
                allocations = _distribute_units(distributable, avail_days, w["workload_weight"], daily_load_map)

                for d, units in allocations.items():
                    if units <= 0:
                        continue
                    d_str = d.strftime("%Y-%m-%d")
                    if d_str == today_str:
                        is_done = 1 if (today_done >= units and today_done > 0) else 0
                        planned_u = max(units, today_done)
                        conn.execute("""
                            INSERT INTO daily_tasks (work_id, scheduled_date, planned_units, completed_units, is_completed)
                            VALUES (?, ?, ?, ?, ?)
                        """, (work_id, d_str, planned_u, today_done, is_done))
                    else:
                        conn.execute("""
                            INSERT INTO daily_tasks (work_id, scheduled_date, planned_units, completed_units, is_completed)
                            VALUES (?, ?, ?, 0, 0)
                        """, (work_id, d_str, units))


def _distribute_units(
    units_to_place: int,
    days: list[date],
    weight: float,
    daily_load_map: dict[date, float],
) -> dict[date, int]:
    """Spreads units across days while putting extra units on the lightest days."""
    n = len(days)
    allocations = {d: 0 for d in days}
    if n == 0 or units_to_place <= 0:
        return allocations

    base = units_to_place // n
    remainder = units_to_place % n

    for d in days:
        allocations[d] = base
        daily_load_map[d] = daily_load_map.get(d, 0.0) + (base * weight)

    for _ in range(remainder):
        best_day = min(days, key=lambda d: (daily_load_map.get(d, 0.0), d))
        allocations[best_day] += 1
        daily_load_map[best_day] = daily_load_map.get(best_day, 0.0) + weight

    return allocations


def update_daily_progress(daily_id: int, new_daily_completed: int, mark_full_done: bool = False) -> bool:
    """
    Updates today's completed units, updates the parent assignment's total progress,
    archives the assignment into academic_records if 100% done, and rebuilds future days.
    Returns True if the entire parent task was just finished.
    """
    today_str = get_local_today().strftime("%Y-%m-%d")
    parent_completed_now = False

    with get_connection() as conn:
        row = conn.execute("""
            SELECT dt.*, w.total_units, w.completed_units AS parent_completed,
                   w.title, w.category, w.subject, w.date_assigned,
                   w.submission_date, w.unit_label, w.description
            FROM daily_tasks dt
            JOIN work w ON w.id = dt.work_id
            WHERE dt.id = ?
        """, (daily_id,)).fetchone()

        if not row:
            return False

        old_daily = row["completed_units"]
        planned = row["planned_units"]
        total_units = row["total_units"]
        old_parent = row["parent_completed"]

        if mark_full_done:
            target_daily = max(planned, old_daily) if new_daily_completed >= planned else planned
        else:
            target_daily = max(0, new_daily_completed)

        delta = target_daily - old_daily
        new_parent_completed = max(0, min(total_units, old_parent + delta))
        actual_delta = new_parent_completed - old_parent
        final_daily = max(0, old_daily + actual_delta)
        is_daily_done = 1 if (final_daily >= planned and planned > 0) else 0

        conn.execute("""
            UPDATE daily_tasks
            SET completed_units = ?, is_completed = ?
            WHERE id = ?
        """, (final_daily, is_daily_done, daily_id))

        if new_parent_completed >= total_units:
            conn.execute("""
                UPDATE work
                SET completed_units = ?, status = 'completed', completed_on = ?
                WHERE id = ?
            """, (total_units, today_str, row["work_id"]))

            conn.execute("""
                INSERT INTO academic_records (
                    work_id, title, category, subject, date_assigned,
                    original_deadline, final_completion_date, total_units, unit_label, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                row["work_id"],
                row["title"],
                row["category"],
                row["subject"],
                row["date_assigned"],
                row["submission_date"],
                today_str,
                total_units,
                row["unit_label"],
                row["description"],
            ))
            parent_completed_now = True
        else:
            conn.execute("""
                UPDATE work
                SET completed_units = ?, status = 'active', completed_on = NULL
                WHERE id = ?
            """, (new_parent_completed, row["work_id"]))

    rebuild_schedule()
    return parent_completed_now