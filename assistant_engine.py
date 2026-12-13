import json
import re
from datetime import datetime, timedelta
from database import (
    get_local_today, get_today_tasks, get_active_work, add_work_item,
    toggle_off_day, add_shopping_item, get_practical_records,
    get_timetable_slots, get_setting
)
from scheduler import rebuild_schedule, CATEGORY_CONFIG

WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}


def _resolve_natural_date(text: str) -> str:
    """Converts words like 'today', 'tomorrow', 'friday', or 'in 4 days' into YYYY-MM-DD."""
    today = get_local_today()
    low = text.lower()

    iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", low)
    if iso_match:
        return iso_match.group(1)

    if "day after tomorrow" in low:
        return (today + timedelta(days=2)).strftime("%Y-%m-%d")
    if "tomorrow" in low:
        return (today + timedelta(days=1)).strftime("%Y-%m-%d")
    if "today" in low:
        return today.strftime("%Y-%m-%d")

    in_days = re.search(r"\bin\s+(\d+)\s+days?\b", low)
    if in_days:
        return (today + timedelta(days=int(in_days.group(1)))).strftime("%Y-%m-%d")

    for name, wd in WEEKDAYS.items():
        if re.search(rf"\b{name}\b", low):
            delta = (wd - today.weekday()) % 7
            if delta == 0:
                delta = 7
            return (today + timedelta(days=delta)).strftime("%Y-%m-%d")

    return (today + timedelta(days=3)).strftime("%Y-%m-%d")


def _detect_category(text: str) -> str:
    low = text.lower()
    mapping = [
        ("practical record", "Practical Record"),
        ("practical", "Practical/Lab"),
        ("lab", "Lab Work"),
        ("homework", "Homework"),
        ("presentation", "Presentation"),
        ("slides", "Presentation"),
        ("project", "Project"),
        ("seminar", "Seminar"),
        ("viva", "Viva Preparation"),
        ("ct", "Class Test (CT)"),
        ("class test", "Class Test (CT)"),
        ("quiz", "Quiz"),
        ("revision", "Revision"),
        ("research", "Research Work"),
        ("case study", "Case Study"),
        ("report", "Report"),
        ("form", "Form/Registration"),
        ("event", "College Event"),
        ("internship", "Internship Work"),
    ]
    for keyword, cat in mapping:
        if keyword in low:
            return cat
    return "Assignment"


def _execute_structured_action(action: dict) -> tuple[str, bool]:
    """Runs a validated database/scheduler action and returns (reply_text, did_change_data)."""
    intent = action.get("intent", "chat")

    if intent == "add_work":
        category = action.get("category") or "Assignment"
        if category not in CATEGORY_CONFIG:
            category = "Assignment"
        cfg = CATEGORY_CONFIG[category]
        today_str = get_local_today().strftime("%Y-%m-%d")
        sub_date = action.get("submission_date") or (get_local_today() + timedelta(days=3)).strftime("%Y-%m-%d")
        if sub_date < today_str:
            sub_date = today_str

        units = max(1, int(action.get("total_units") or 5))
        title = (action.get("title") or f"New {category}").strip()
        subject = (action.get("subject") or "").strip() or None

        add_work_item({
            "title": title,
            "work_group": cfg["group"],
            "category": category,
            "subject": subject,
            "date_assigned": today_str,
            "submission_date": sub_date,
            "total_units": units,
            "unit_label": action.get("unit_label") or cfg["unit"],
            "workload_weight": cfg["weight"],
            "description": "Added via Adment Assistant",
        })
        rebuild_schedule()
        return (
            f"Scheduled '{title}' ({category}, {units} {action.get('unit_label') or cfg['unit']}) "
            f"due {sub_date} with your 1-day buffer protected, Jayy!",
            True,
        )

    if intent == "add_off_day":
        target_date = action.get("off_date") or (get_local_today() + timedelta(days=1)).strftime("%Y-%m-%d")
        reason = action.get("reason") or "Off Day"
        added = toggle_off_day(target_date, reason)
        if not added:
            # Re-enable so saying "mark off day" always ensures it is marked off
            toggle_off_day(target_date, reason)
        rebuild_schedule()
        return (
            f"Marked {target_date} as an Off-Day ({reason}) and shifted your workload around it.",
            True,
        )

    if intent == "add_shopping":
        item = (action.get("item_name") or "").strip()
        if not item:
            return "Tell me what item you'd like added to your To-Buy list, Jayy.", False
        qty = str(action.get("quantity_needed") or "1")
        add_shopping_item(item, qty, "Stationery")
        return f"Added '{item}' ({qty}) to your To-Buy checklist!", True

    return action.get("reply") or "Done!", False


def _rule_based_fallback(user_text: str) -> tuple[str, bool]:
    """Fast, 100% offline natural-language parser when offline or without an API key."""
    low = user_text.lower().strip()

    # 1. Check today's tasks
    if any(k in low for k in ["today", "left", "what do i have", "my work", "pending work"]):
        tasks = get_today_tasks()
        pending = [t for t in tasks if not t["is_completed"]]
        if not pending:
            return "All compulsory work for today is finished, Jayy! Your bunny is proud.", False
        lines = [
            f"• {t['title']}: {max(0, t['planned_units'] - t['daily_completed'])} {t['unit_label']} left today (Due {t['submission_date']})"
            for t in pending
        ]
        return "Here is what's left for today, Jayy:\n" + "\n".join(lines), False

    # 2. Check timetable / classes
    if any(k in low for k in ["timetable", "classes", "lecture", "schedule for"]):
        day_name = datetime.now().strftime("%A")
        for wd in WEEKDAYS:
            if wd in low:
                day_name = wd.capitalize()
                break
        slots = get_timetable_slots(day_name)
        if not slots:
            return f"You have no classes logged on your timetable for {day_name}, Jayy.", False
        lines = [
            f"• {s['time_slot']} — {s['subject_name']} ({s['slot_type']})"
            + (f" [{s['room']}]" if s.get("room") else "")
            for s in slots
        ]
        return f"{day_name}'s Timetable:\n" + "\n".join(lines), False

    # 3. Check pending practical records
    if "practical" in low or "viva" in low:
        recs = get_practical_records()
        unwritten = [r for r in recs if r["record_status"] != "Completed & Signed"]
        if not unwritten:
            return "Every logged practical record is completed and signed!", False
        lines = [f"• {r['exp_number']} ({r['subject_name']}): {r['record_status']}" for r in unwritten[:5]]
        return f"You have {len(unwritten)} practical record(s) still in progress:\n" + "\n".join(lines), False

    # 4. Mark an Off-Day
    if "off day" in low or "off-day" in low or "day off" in low:
        target_date = _resolve_natural_date(user_text)
        return _execute_structured_action({
            "intent": "add_off_day",
            "off_date": target_date,
            "reason": "Scheduled via Assistant",
        })

    # 5. Add to To-Buy / Shopping List
    if any(k in low for k in ["to buy", "to-buy", "shopping list", "buy "]):
        cleaned = re.sub(
            r"^(add|put|remind me to)\s+", "", user_text.strip(), flags=re.IGNORECASE
        )
        cleaned = re.sub(
            r"\b(to my (to-?buy|shopping) list|to buy)\b", "", cleaned, flags=re.IGNORECASE
        ).strip()
        if cleaned:
            return _execute_structured_action({
                "intent": "add_shopping",
                "item_name": cleaned,
                "quantity_needed": "1",
            })

    # 6. Add Work / Assignment / CT / Homework
    if any(k in low for k in ["add ", "schedule ", "assign ", "homework", "assignment", "presentation", "ct "]):
        cat = _detect_category(user_text)
        cfg = CATEGORY_CONFIG[cat]
        sub_date = _resolve_natural_date(user_text)

        units_match = re.search(r"\b(\d+)\s*(pages?|slides?|topics?|experiments?|units?|questions?|tasks?|milestones?)\b", low)
        units = int(units_match.group(1)) if units_match else 5

        # Extract clean title by stripping command boilerplate
        title = re.sub(r"^(please\s+)?(add|schedule|create)\s+(an?\s+)?", "", user_text.strip(), flags=re.IGNORECASE)
        title = re.sub(r"\b(due|by|before|on)\s+.*$", "", title, flags=re.IGNORECASE).strip()
        if not title:
            title = f"New {cat}"

        return _execute_structured_action({
            "intent": "add_work",
            "title": title[0].upper() + title[1:],
            "category": cat,
            "submission_date": sub_date,
            "total_units": units,
            "unit_label": cfg["unit"],
        })

    # 7. Active deadlines summary
    if "deadline" in low or "upcoming" in low or "all work" in low:
        works = get_active_work()
        if not works:
            return "You have no active pending deadlines right now, Jayy!", False
        lines = [
            f"• {w['title']} ({w['category']}) — Due {w['submission_date']} ({w['completed_units']}/{w['total_units']} {w['unit_label']})"
            for w in works[:5]
        ]
        return "Your upcoming active work:\n" + "\n".join(lines), False

    return (
        "Here are examples of what you can tell me anytime (even offline), Jayy:\n"
        "• \"Add assignment 8 pages Forensic Chemistry due Friday\"\n"
        "• \"Mark tomorrow as an off day\"\n"
        "• \"Add A4 ruled sheets to my to-buy list\"\n"
        "• \"What do I have today?\" or \"Show Monday timetable\"",
        False,
    )


def process_assistant_query(user_text: str) -> tuple[str, bool]:
    """
    Processes a typed or spoken command.
    Uses Google Gemini AI if an API key is saved in Settings; otherwise runs the offline parser seamlessly.
    """
    api_key = get_setting("gemini_api_key", "").strip()
    if api_key:
        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            today_str = get_local_today().strftime("%Y-%m-%d (%A)")
            today_tasks = get_today_tasks()
            active_work = get_active_work()

            prompt = f"""
You are ADMENT, Jayy's warm, concise personal academic secretary.
Today's local date is {today_str}.
Today's tasks: {json.dumps(today_tasks, default=str)}
All active work: {json.dumps(active_work, default=str)}

User message: "{user_text}"

Respond ONLY with valid JSON (no markdown fences) matching one of these intents:
1. Add work: {{"intent": "add_work", "title": "...", "category": "Assignment|Homework|Practical Record|Presentation|Project|Class Test (CT)|...", "subject": "...", "submission_date": "YYYY-MM-DD", "total_units": 5, "unit_label": "pages"}}
2. Add off-day: {{"intent": "add_off_day", "off_date": "YYYY-MM-DD", "reason": "..."}}
3. Add shopping item: {{"intent": "add_shopping", "item_name": "...", "quantity_needed": "1"}}
4. General answer / schedule summary: {{"intent": "chat", "reply": "Concise helpful answer addressed to Jayy"}}
"""
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            raw = (resp.text or "").strip()
            raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
            parsed = json.loads(raw)
            return _execute_structured_action(parsed)
        except Exception:
            # Seamlessly fall back to offline smart parser on network/key errors
            pass

    return _rule_based_fallback(user_text)