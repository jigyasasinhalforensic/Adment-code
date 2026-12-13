import shutil
from datetime import datetime, timedelta
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QStackedWidget, QScrollArea, QFrame, QCheckBox,
    QLineEdit, QMessageBox, QDateEdit, QFileDialog
)
from database import (
    get_local_today, get_today_tasks, get_active_work, get_work_by_id,
    add_work_item, update_work_item, delete_work_item, get_academic_records,
    get_off_days, toggle_off_day, create_manual_backup, DB_PATH
)
from scheduler import rebuild_schedule, update_daily_progress
from ui.bunny_widget import BunnyRewardWidget
from ui.add_work_dialog import AddWorkDialog


class DailyTaskCard(QFrame):
    """Represents one scheduled daily task slice on the minimal Homepage."""

    def __init__(self, task: dict, on_progress_changed, parent=None):
        super().__init__(parent)
        self.task = task
        self.on_progress_changed = on_progress_changed
        self.setObjectName("TaskCard")
        is_done = bool(task["is_completed"])
        self.setProperty("completed", "true" if is_done else "false")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(14)

        # 1. One-click checkbox for today's planned slice
        self.checkbox = QCheckBox()
        self.checkbox.setChecked(is_done)
        self.checkbox.stateChanged.connect(self._on_check_toggled)
        layout.addWidget(self.checkbox)

        # 2. Title, category pill, and progress summary
        info_col = QVBoxLayout()
        info_col.setSpacing(4)

        top_row = QHBoxLayout()
        title_lbl = QLabel(task["title"])
        title_lbl.setObjectName("TaskTitle")
        if is_done:
            title_lbl.setStyleSheet("color: #8E827A; text-decoration: line-through;")
        top_row.addWidget(title_lbl)

        badge = QLabel(task["category"])
        badge.setObjectName("BadgePill")
        top_row.addWidget(badge)
        top_row.addStretch()
        info_col.addLayout(top_row)

        sub_parts = []
        if task.get("subject"):
            sub_parts.append(task["subject"])
        sub_parts.append(f"Due {task['submission_date']} (1-day buffer protected)")
        sub_parts.append(
            f"Overall: {task['parent_completed']}/{task['total_units']} {task['unit_label']}"
        )
        meta_lbl = QLabel("  •  ".join(sub_parts))
        meta_lbl.setObjectName("TaskMeta")
        info_col.addWidget(meta_lbl)

        layout.addLayout(info_col, stretch=1)

        # 3. Quick - / + Stepper for partial or ahead-of-schedule progress
        stepper_box = QHBoxLayout()
        stepper_box.setSpacing(6)

        minus_btn = QPushButton("−")
        minus_btn.setObjectName("StepperBtn")
        minus_btn.setToolTip("Decrease completed units today")
        minus_btn.clicked.connect(lambda: self._step(-1))

        count_lbl = QLabel(
            f"{task['daily_completed']} / {task['planned_units']} {task['unit_label']}"
        )
        count_lbl.setStyleSheet("font-weight: 600; color: #2C2522; padding: 0 6px;")

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("StepperBtn")
        plus_btn.setToolTip("Increase completed units today (extra work reduces tomorrow's load)")
        plus_btn.clicked.connect(lambda: self._step(1))

        stepper_box.addWidget(minus_btn)
        stepper_box.addWidget(count_lbl)
        stepper_box.addWidget(plus_btn)
        layout.addLayout(stepper_box)

    def _on_check_toggled(self, state: int):
        checked = state == Qt.Checked.value
        target = self.task["planned_units"] if checked else 0
        self.on_progress_changed(self.task["daily_id"], target, checked)

    def _step(self, delta: int):
        new_val = max(0, self.task["daily_completed"] + delta)
        mark_done = new_val >= self.task["planned_units"]
        self.on_progress_changed(self.task["daily_id"], new_val, mark_done)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ADMENT — Academic Work & Scheduling Assistant")
        self.resize(1120, 740)
        self.nav_buttons: list[QPushButton] = []
        self.celebrate_parent_completion = False
        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------------- LEFT SIDEBAR ----------------
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(235)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(16, 22, 16, 20)
        sb_layout.setSpacing(6)

        brand_row = QHBoxLayout()
        monogram = QLabel("JS")
        monogram.setObjectName("JigyasaMonogram")
        monogram.setFixedSize(34, 34)
        monogram.setAlignment(Qt.AlignCenter)
        monogram.setToolTip("Jigyasa Sinhal — Personal Workspace")

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(0)
        b_title = QLabel("ADMENT")
        b_title.setObjectName("BrandTitle")
        b_sub = QLabel("ACADEMIC SECRETARY")
        b_sub.setObjectName("BrandSubtitle")
        brand_text_col.addWidget(b_title)
        brand_text_col.addWidget(b_sub)

        brand_row.addWidget(monogram)
        brand_row.addSpacing(8)
        brand_row.addLayout(brand_text_col)
        brand_row.addStretch()
        sb_layout.addLayout(brand_row)
        sb_layout.addSpacing(18)

        nav_items = [
            ("Home", 0),
            ("Academic Work", 1),
            ("Off-Days & Schedule", 2),
            ("Academic Records", 3),
            ("Practical / Lab Records", 4),
            ("Subjects & Syllabus", 4),
            ("Timetable", 4),
            ("To Buy & Stationery", 4),
            ("Image & File Library", 4),
            ("Settings", 5),
        ]

        for label, page_idx in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("NavBtn")
            btn.clicked.connect(lambda checked=False, idx=page_idx, b=btn: self._switch_page(idx, b))
            sb_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        sb_layout.addStretch()
        root.addWidget(sidebar)

        # ---------------- RIGHT STACKED PAGES ----------------
        self.stack = QStackedWidget()
        root.addWidget(self.stack, stretch=1)

        self.stack.addWidget(self._build_homepage())          # 0: Minimal Homepage
        self.stack.addWidget(self._build_work_manager_page()) # 1: Active Work Manager
        self.stack.addWidget(self._build_off_days_page())     # 2: Off-Days Manager
        self.stack.addWidget(self._build_records_page())      # 3: Academic Records
        self.stack.addWidget(self._build_stage_roadmap_page())# 4: Future Modules Placeholder
        self.stack.addWidget(self._build_settings_page())     # 5: Settings & Backup

        self._switch_page(0, self.nav_buttons[0])

    # ==========================================================
    # PAGE 0: MINIMAL HOMEPAGE
    # ==========================================================
    def _build_homepage(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 22)
        layout.setSpacing(18)

        header_row = QHBoxLayout()
        greet_col = QVBoxLayout()
        greet_col.setSpacing(2)

        self.greeting_lbl = QLabel("Good day, Jayy")
        self.greeting_lbl.setObjectName("GreetingLabel")
        self.date_lbl = QLabel("")
        self.date_lbl.setObjectName("DateSubLabel")

        greet_col.addWidget(self.greeting_lbl)
        greet_col.addWidget(self.date_lbl)
        header_row.addLayout(greet_col)
        header_row.addStretch()

        add_btn = QPushButton("+ Add Work")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._open_add_work_dialog)
        header_row.addWidget(add_btn)
        layout.addLayout(header_row)

        self.today_heading = QLabel("Today's Compulsory Work")
        self.today_heading.setObjectName("SectionHeading")
        layout.addWidget(self.today_heading)

        self.today_scroll = QScrollArea()
        self.today_scroll.setWidgetResizable(True)
        self.today_container = QWidget()
        self.today_list_layout = QVBoxLayout(self.today_container)
        self.today_list_layout.setContentsMargins(0, 0, 0, 0)
        self.today_list_layout.setSpacing(10)
        self.today_scroll.setWidget(self.today_container)
        layout.addWidget(self.today_scroll, stretch=1)

        # Compact Bottom Command Bar + Expandable Chat Drawer
        assistant_wrapper = QVBoxLayout()
        assistant_wrapper.setSpacing(0)

        self.chat_drawer = QFrame()
        self.chat_drawer.setObjectName("ChatDrawer")
        self.chat_drawer.setVisible(False)
        drawer_layout = QVBoxLayout(self.chat_drawer)
        drawer_layout.setContentsMargins(16, 12, 16, 12)
        drawer_layout.setSpacing(8)

        drawer_top = QHBoxLayout()
        d_title = QLabel("Adment Assistant")
        d_title.setStyleSheet("font-weight: 600; color: #B83B3A;")
        close_drawer_btn = QPushButton("Hide")
        close_drawer_btn.setObjectName("SecondaryBtn")
        close_drawer_btn.setMaximumWidth(64)
        close_drawer_btn.clicked.connect(lambda: self.chat_drawer.setVisible(False))
        drawer_top.addWidget(d_title)
        drawer_top.addStretch()
        drawer_top.addWidget(close_drawer_btn)
        drawer_layout.addLayout(drawer_top)

        self.chat_history_lbl = QLabel(
            "Hi Jayy! Ask me what you have today, or try:\n"
            "• \"What do I have today?\"\n"
            "• \"Add work\""
        )
        self.chat_history_lbl.setWordWrap(True)
        self.chat_history_lbl.setStyleSheet("color: #4A3F3A; font-size: 13px; padding: 4px 0;")
        drawer_layout.addWidget(self.chat_history_lbl)

        assistant_wrapper.addWidget(self.chat_drawer)

        cmd_bar = QFrame()
        cmd_bar.setObjectName("CommandBarContainer")
        cmd_layout = QHBoxLayout(cmd_bar)
        cmd_layout.setContentsMargins(12, 8, 12, 8)
        cmd_layout.setSpacing(8)

        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("Ask Adment or type a quick command (e.g., 'What is left today?')...")
        self.cmd_input.setStyleSheet("border: none; background: transparent;")
        self.cmd_input.returnPressed.connect(self._handle_local_command)

        mic_btn = QPushButton("Mic")
        mic_btn.setObjectName("SecondaryBtn")
        mic_btn.setToolTip("Voice control unlocks in Stage 5")
        mic_btn.clicked.connect(self._on_mic_clicked)

        send_btn = QPushButton("Ask")
        send_btn.setObjectName("PrimaryBtn")
        send_btn.clicked.connect(self._handle_local_command)

        cmd_layout.addWidget(self.cmd_input, stretch=1)
        cmd_layout.addWidget(mic_btn)
        cmd_layout.addWidget(send_btn)
        assistant_wrapper.addWidget(cmd_bar)

        layout.addLayout(assistant_wrapper)
        return page

    # ==========================================================
    # PAGE 1: ALL ACTIVE WORK (EDIT / DELETE)
    # ==========================================================
    def _build_work_manager_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("All Active College Work")
        title.setObjectName("GreetingLabel")
        add_btn = QPushButton("+ Add Work")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._open_add_work_dialog)
        top.addWidget(title)
        top.addStretch()
        top.addWidget(add_btn)
        layout.addLayout(top)

        self.work_scroll = QScrollArea()
        self.work_scroll.setWidgetResizable(True)
        self.work_container = QWidget()
        self.work_list_layout = QVBoxLayout(self.work_container)
        self.work_list_layout.setSpacing(10)
        self.work_scroll.setWidget(self.work_container)
        layout.addWidget(self.work_scroll, stretch=1)
        return page

    # ==========================================================
    # PAGE 2: OFF-DAYS & WORKLOAD REDISTRIBUTION
    # ==========================================================
    def _build_off_days_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(14)

        title = QLabel("Off-Days & Buffer Schedule")
        title.setObjectName("GreetingLabel")
        desc = QLabel(
            "Adment schedules across all 7 days by default while protecting 1 full buffer day before every deadline. "
            "Mark any date below as an Off-Day and Adment will automatically shift work around it."
        )
        desc.setWordWrap(True)
        desc.setObjectName("DateSubLabel")

        picker_row = QHBoxLayout()
        tmrw = get_local_today() + timedelta(days=1)
        self.off_date_edit = QDateEdit(QDate(tmrw.year, tmrw.month, tmrw.day))
        self.off_date_edit.setCalendarPopup(True)
        self.off_date_edit.setDisplayFormat("yyyy-MM-dd")

        self.off_reason_input = QLineEdit()
        self.off_reason_input.setPlaceholderText("Reason (e.g., Sunday rest, travel, college fest)")

        toggle_btn = QPushButton("Toggle Off-Day")
        toggle_btn.setObjectName("PrimaryBtn")
        toggle_btn.clicked.connect(self._on_toggle_off_day)

        picker_row.addWidget(self.off_date_edit)
        picker_row.addWidget(self.off_reason_input, stretch=1)
        picker_row.addWidget(toggle_btn)

        layout.addWidget(title)
        layout.addWidget(desc)
        layout.addLayout(picker_row)

        self.off_days_list_layout = QVBoxLayout()
        layout.addLayout(self.off_days_list_layout)
        layout.addStretch()
        return page

    # ==========================================================
    # PAGE 3: COMPLETED ACADEMIC RECORDS
    # ==========================================================
    def _build_records_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(14)

        title = QLabel("Academic Records (Completed Work)")
        title.setObjectName("GreetingLabel")
        layout.addWidget(title)

        self.records_scroll = QScrollArea()
        self.records_scroll.setWidgetResizable(True)
        self.records_container = QWidget()
        self.records_list_layout = QVBoxLayout(self.records_container)
        self.records_list_layout.setSpacing(10)
        self.records_scroll.setWidget(self.records_container)
        layout.addWidget(self.records_scroll, stretch=1)
        return page

    # ==========================================================
    # PAGE 4: UPCOMING STAGES ROADMAP
    # ==========================================================
    def _build_stage_roadmap_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(12)

        title = QLabel("Scheduled for Upcoming Stages")
        title.setObjectName("GreetingLabel")
        body = QLabel(
            "You are running Stage 1 (Core Scheduling Engine & Minimal Workspace).\n\n"
            "• Stage 2: 12:00 PM & 8:00 PM local desktop reminders\n"
            "• Stage 3: Subjects, Syllabus, CT Revision Planner, Practical Records & Timetable\n"
            "• Stage 4: To Buy, Stationery Inventory, A4 Collage Maker & File Attachments\n"
            "• Stage 5: Full Gemini AI Assistant & Voice Commands"
        )
        body.setStyleSheet("color: #4A3F3A; font-size: 14px; line-height: 1.6;")
        layout.addWidget(title)
        layout.addWidget(body)
        layout.addStretch()
        return page

    # ==========================================================
    # PAGE 5: SETTINGS & BACKUP / RESTORE
    # ==========================================================
    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(14)

        title = QLabel("Settings & Data Integrity")
        title.setObjectName("GreetingLabel")
        layout.addWidget(title)

        info = QLabel(f"Local SQLite Database: {DB_PATH}\nAutomatic daily backups are saved in data/backups/.")
        info.setObjectName("DateSubLabel")
        layout.addWidget(info)

        btn_row = QHBoxLayout()
        backup_btn = QPushButton("Create Manual Backup Now")
        backup_btn.setObjectName("PrimaryBtn")
        backup_btn.clicked.connect(self._on_manual_backup)

        restore_btn = QPushButton("Restore from Backup...")
        restore_btn.setObjectName("SecondaryBtn")
        restore_btn.clicked.connect(self._on_restore_backup)

        btn_row.addWidget(backup_btn)
        btn_row.addWidget(restore_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        layout.addStretch()
        return page

    # ==========================================================
    # NAVIGATION & DATA REFRESH
    # ==========================================================
    def _switch_page(self, index: int, clicked_btn: QPushButton):
        self.stack.setCurrentIndex(index)
        for b in self.nav_buttons:
            b.setProperty("active", "true" if b is clicked_btn else "false")
            b.style().unpolish(b)
            b.style().polish(b)
        self.refresh_all()

    def refresh_all(self):
        today = get_local_today()
        hour = datetime.now().hour
        salutation = "Good morning" if hour < 12 else ("Good afternoon" if hour < 17 else "Good evening")
        self.greeting_lbl.setText(f"{salutation}, Jayy")
        self.date_lbl.setText(today.strftime("%A, %d %B %Y  •  Local System Time"))

        self._render_today_tasks()
        self._render_active_work()
        self._render_off_days()
        self._render_records()

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _render_today_tasks(self):
        self._clear_layout(self.today_list_layout)
        tasks = get_today_tasks()

        if not tasks:
            self.today_list_layout.addStretch()
            self.today_list_layout.addWidget(
                BunnyRewardWidget(full_celebration=self.celebrate_parent_completion)
            )
            self.today_list_layout.addStretch()
            self.celebrate_parent_completion = False
            return

        all_done = all(bool(t["is_completed"]) for t in tasks)
        for t in tasks:
            card = DailyTaskCard(t, self._on_daily_progress_changed)
            self.today_list_layout.addWidget(card)

        if all_done:
            self.today_list_layout.addSpacing(12)
            self.today_list_layout.addWidget(
                BunnyRewardWidget(full_celebration=self.celebrate_parent_completion)
            )
            self.celebrate_parent_completion = False

        self.today_list_layout.addStretch()

    def _on_daily_progress_changed(self, daily_id: int, new_units: int, mark_done: bool):
        parent_finished = update_daily_progress(daily_id, new_units, mark_full_done=mark_done)
        if parent_finished:
            self.celebrate_parent_completion = True
        self.refresh_all()

    def _render_active_work(self):
        self._clear_layout(self.work_list_layout)
        works = get_active_work()
        if not works:
            empty = QLabel("No active assignments right now. Click '+ Add Work' to schedule something.")
            empty.setObjectName("DateSubLabel")
            self.work_list_layout.addWidget(empty)
            self.work_list_layout.addStretch()
            return

        for w in works:
            card = QFrame()
            card.setObjectName("TaskCard")
            row = QHBoxLayout(card)
            row.setContentsMargins(16, 12, 16, 12)

            info = QVBoxLayout()
            t_lbl = QLabel(f"{w['title']}  [{w['category']}]")
            t_lbl.setObjectName("TaskTitle")
            m_lbl = QLabel(
                f"Subject: {w.get('subject') or 'General'}  •  "
                f"Deadline: {w['submission_date']}  •  "
                f"Progress: {w['completed_units']}/{w['total_units']} {w['unit_label']}"
            )
            m_lbl.setObjectName("TaskMeta")
            info.addWidget(t_lbl)
            info.addWidget(m_lbl)
            row.addLayout(info, stretch=1)

            edit_btn = QPushButton("Edit")
            edit_btn.setObjectName("SecondaryBtn")
            edit_btn.clicked.connect(lambda checked=False, wid=w["id"]: self._open_edit_work_dialog(wid))

            del_btn = QPushButton("Delete")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda checked=False, wid=w["id"]: self._delete_work(wid))

            row.addWidget(edit_btn)
            row.addWidget(del_btn)
            self.work_list_layout.addWidget(card)

        self.work_list_layout.addStretch()

    def _render_off_days(self):
        self._clear_layout(self.off_days_list_layout)
        days = get_off_days()
        if not days:
            lbl = QLabel("No off-days marked yet.")
            lbl.setObjectName("DateSubLabel")
            self.off_days_list_layout.addWidget(lbl)
            return

        for d in days:
            row = QHBoxLayout()
            lbl = QLabel(f"• {d['off_date']} — {d.get('reason') or 'Off Day'}")
            rem = QPushButton("Remove")
            rem.setObjectName("DangerBtn")
            rem.clicked.connect(lambda checked=False, dt=d["off_date"]: self._remove_off_day(dt))
            row.addWidget(lbl)
            row.addStretch()
            row.addWidget(rem)
            self.off_days_list_layout.addLayout(row)

    def _render_records(self):
        self._clear_layout(self.records_list_layout)
        recs = get_academic_records()
        if not recs:
            lbl = QLabel("Completed assignments will automatically appear here.")
            lbl.setObjectName("DateSubLabel")
            self.records_list_layout.addWidget(lbl)
            self.records_list_layout.addStretch()
            return

        for r in recs:
            card = QFrame()
            card.setObjectName("TaskCard")
            col = QVBoxLayout(card)
            col.setContentsMargins(16, 12, 16, 12)
            t = QLabel(f"{r['title']} ({r['category']})")
            t.setObjectName("TaskTitle")
            m = QLabel(
                f"Subject: {r.get('subject') or 'General'}  •  "
                f"Completed on {r['final_completion_date']} (Deadline: {r['original_deadline']})  •  "
                f"{r['total_units']} {r['unit_label']}"
            )
            m.setObjectName("TaskMeta")
            col.addWidget(t)
            col.addWidget(m)
            self.records_list_layout.addWidget(card)

        self.records_list_layout.addStretch()

    # ==========================================================
    # DIALOGS & LOCAL COMMAND BAR ACTIONS
    # ==========================================================
    def _open_add_work_dialog(self):
        dlg = AddWorkDialog(parent=self)
        if dlg.exec():
            add_work_item(dlg.get_data())
            rebuild_schedule()
            self.refresh_all()

    def _open_edit_work_dialog(self, work_id: int):
        w = get_work_by_id(work_id)
        if not w:
            return
        dlg = AddWorkDialog(existing_work=w, parent=self)
        if dlg.exec():
            update_work_item(work_id, dlg.get_data())
            rebuild_schedule()
            self.refresh_all()

    def _delete_work(self, work_id: int):
        reply = QMessageBox.question(
            self, "Delete Work", "Delete this work item and remove its scheduled daily goals?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            delete_work_item(work_id)
            rebuild_schedule()
            self.refresh_all()

    def _on_toggle_off_day(self):
        d_str = self.off_date_edit.date().toString("yyyy-MM-dd")
        reason = self.off_reason_input.text().strip() or "Off Day"
        toggle_off_day(d_str, reason)
        self.off_reason_input.clear()
        rebuild_schedule()
        self.refresh_all()

    def _remove_off_day(self, d_str: str):
        toggle_off_day(d_str)
        rebuild_schedule()
        self.refresh_all()

    def _on_manual_backup(self):
        dest = create_manual_backup()
        QMessageBox.information(self, "Backup Created", f"Database backed up to:\n{dest}")

    def _on_restore_backup(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Backup File", str(DB_PATH.parent), "SQLite DB (*.db)")
        if path:
            shutil.copy2(path, DB_PATH)
            rebuild_schedule()
            self.refresh_all()
            QMessageBox.information(self, "Restored", "Database restored successfully.")

    def _on_mic_clicked(self):
        self.chat_drawer.setVisible(True)
        self.chat_history_lbl.setText(
            "Voice input is scheduled for Stage 5 once our core scheduling and reminders are rock-solid. "
            "For now, type any command below!"
        )

    def _handle_local_command(self):
        text = self.cmd_input.text().strip()
        if not text:
            return
        self.cmd_input.clear()
        self.chat_drawer.setVisible(True)
        low = text.lower()

        if "today" in low or "left" in low or "what do i have" in low:
            tasks = get_today_tasks()
            pending = [t for t in tasks if not t["is_completed"]]
            if not pending:
                self.chat_history_lbl.setText("You have finished all compulsory work for today, Jayy!")
            else:
                lines = [
                    f"• {t['title']}: {t['planned_units'] - t['daily_completed']} {t['unit_label']} remaining today (Due {t['submission_date']})"
                    for t in pending
                ]
                self.chat_history_lbl.setText("Here is what's on your plate today, Jayy:\n" + "\n".join(lines))
        elif "add" in low:
            self.chat_history_lbl.setText("Opening the Add Work form for you, Jayy...")
            self._open_add_work_dialog()
        else:
            self.chat_history_lbl.setText(
                f"You asked: \"{text}\"\n"
                "Offline Stage 1 rule-based commands active! Try asking \"What do I have today?\" or \"Add work\". "
                "Full Gemini AI natural-language actions unlock in Stage 5."
            )
            import shutil
from datetime import datetime, timedelta
from PySide6.QtCore import Qt, QDate, QTime
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QStackedWidget, QScrollArea, QFrame, QCheckBox,
    QLineEdit, QMessageBox, QDateEdit, QTimeEdit, QFileDialog
)
from database import (
    get_local_today, get_today_tasks, get_active_work, get_work_by_id,
    add_work_item, update_work_item, delete_work_item, get_academic_records,
    get_off_days, toggle_off_day, create_manual_backup,
    get_setting, set_setting, DB_PATH
)
from scheduler import rebuild_schedule, update_daily_progress
from ui.bunny_widget import BunnyRewardWidget
from ui.add_work_dialog import AddWorkDialog


class DailyTaskCard(QFrame):
    """Represents one scheduled daily task slice on the minimal Homepage."""

    def __init__(self, task: dict, on_progress_changed, parent=None):
        super().__init__(parent)
        self.task = task
        self.on_progress_changed = on_progress_changed
        self.setObjectName("TaskCard")
        is_done = bool(task["is_completed"])
        self.setProperty("completed", "true" if is_done else "false")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(14)

        # 1. One-click checkbox for today's planned slice
        self.checkbox = QCheckBox()
        self.checkbox.setChecked(is_done)
        self.checkbox.stateChanged.connect(self._on_check_toggled)
        layout.addWidget(self.checkbox)

        # 2. Title, category pill, and progress summary
        info_col = QVBoxLayout()
        info_col.setSpacing(4)

        top_row = QHBoxLayout()
        title_lbl = QLabel(task["title"])
        title_lbl.setObjectName("TaskTitle")
        if is_done:
            title_lbl.setStyleSheet("color: #8E827A; text-decoration: line-through;")
        top_row.addWidget(title_lbl)

        badge = QLabel(task["category"])
        badge.setObjectName("BadgePill")
        top_row.addWidget(badge)
        top_row.addStretch()
        info_col.addLayout(top_row)

        sub_parts = []
        if task.get("subject"):
            sub_parts.append(task["subject"])
        sub_parts.append(f"Due {task['submission_date']} (1-day buffer protected)")
        sub_parts.append(
            f"Overall: {task['parent_completed']}/{task['total_units']} {task['unit_label']}"
        )
        meta_lbl = QLabel("  •  ".join(sub_parts))
        meta_lbl.setObjectName("TaskMeta")
        info_col.addWidget(meta_lbl)

        layout.addLayout(info_col, stretch=1)

        # 3. Quick - / + Stepper for partial or ahead-of-schedule progress
        stepper_box = QHBoxLayout()
        stepper_box.setSpacing(6)

        minus_btn = QPushButton("−")
        minus_btn.setObjectName("StepperBtn")
        minus_btn.setToolTip("Decrease completed units today")
        minus_btn.clicked.connect(lambda: self._step(-1))

        count_lbl = QLabel(
            f"{task['daily_completed']} / {task['planned_units']} {task['unit_label']}"
        )
        count_lbl.setStyleSheet("font-weight: 600; color: #2C2522; padding: 0 6px;")

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("StepperBtn")
        plus_btn.setToolTip("Increase completed units today (extra work reduces tomorrow's load)")
        plus_btn.clicked.connect(lambda: self._step(1))

        stepper_box.addWidget(minus_btn)
        stepper_box.addWidget(count_lbl)
        stepper_box.addWidget(plus_btn)
        layout.addLayout(stepper_box)

    def _on_check_toggled(self, state: int):
        checked = state == Qt.Checked.value
        target = self.task["planned_units"] if checked else 0
        self.on_progress_changed(self.task["daily_id"], target, checked)

    def _step(self, delta: int):
        new_val = max(0, self.task["daily_completed"] + delta)
        mark_done = new_val >= self.task["planned_units"]
        self.on_progress_changed(self.task["daily_id"], new_val, mark_done)


class MainWindow(QMainWindow):
    def __init__(self, reminder_engine=None):
        super().__init__()
        self.reminder_engine = reminder_engine
        self.setWindowTitle("ADMENT — Academic Work & Scheduling Assistant")
        self.resize(1120, 740)
        self.nav_buttons: list[QPushButton] = []
        self.celebrate_parent_completion = False
        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------------- LEFT SIDEBAR ----------------
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(235)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(16, 22, 16, 20)
        sb_layout.setSpacing(6)

        brand_row = QHBoxLayout()
        monogram = QLabel("JS")
        monogram.setObjectName("JigyasaMonogram")
        monogram.setFixedSize(34, 34)
        monogram.setAlignment(Qt.AlignCenter)
        monogram.setToolTip("Jigyasa Sinhal — Personal Workspace")

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(0)
        b_title = QLabel("ADMENT")
        b_title.setObjectName("BrandTitle")
        b_sub = QLabel("ACADEMIC SECRETARY")
        b_sub.setObjectName("BrandSubtitle")
        brand_text_col.addWidget(b_title)
        brand_text_col.addWidget(b_sub)

        brand_row.addWidget(monogram)
        brand_row.addSpacing(8)
        brand_row.addLayout(brand_text_col)
        brand_row.addStretch()
        sb_layout.addLayout(brand_row)
        sb_layout.addSpacing(18)

        # Double '&&' tells Windows to display a real '&' symbol in button labels
        nav_items = [
            ("Home", 0),
            ("Academic Work", 1),
            ("Off-Days && Schedule", 2),
            ("Academic Records", 3),
            ("Practical / Lab Records", 4),
            ("Subjects && Syllabus", 4),
            ("Timetable", 4),
            ("To Buy && Stationery", 4),
            ("Image && File Library", 4),
            ("Settings", 5),
        ]

        for label, page_idx in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("NavBtn")
            btn.clicked.connect(lambda checked=False, idx=page_idx, b=btn: self._switch_page(idx, b))
            sb_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        sb_layout.addStretch()
        root.addWidget(sidebar)

        # ---------------- RIGHT STACKED PAGES ----------------
        self.stack = QStackedWidget()
        root.addWidget(self.stack, stretch=1)

        self.stack.addWidget(self._build_homepage())           # 0: Minimal Homepage
        self.stack.addWidget(self._build_work_manager_page())  # 1: Active Work Manager
        self.stack.addWidget(self._build_off_days_page())      # 2: Off-Days Manager
        self.stack.addWidget(self._build_records_page())       # 3: Academic Records
        self.stack.addWidget(self._build_stage_roadmap_page()) # 4: Future Modules Placeholder
        self.stack.addWidget(self._build_settings_page())      # 5: Settings, Reminders & Backup

        self._switch_page(0, self.nav_buttons[0])

    # ==========================================================
    # PAGE 0: MINIMAL HOMEPAGE
    # ==========================================================
    def _build_homepage(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 22)
        layout.setSpacing(18)

        header_row = QHBoxLayout()
        greet_col = QVBoxLayout()
        greet_col.setSpacing(2)

        self.greeting_lbl = QLabel("Good day, Jayy")
        self.greeting_lbl.setObjectName("GreetingLabel")
        self.date_lbl = QLabel("")
        self.date_lbl.setObjectName("DateSubLabel")

        greet_col.addWidget(self.greeting_lbl)
        greet_col.addWidget(self.date_lbl)
        header_row.addLayout(greet_col)
        header_row.addStretch()

        add_btn = QPushButton("+ Add Work")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._open_add_work_dialog)
        header_row.addWidget(add_btn)
        layout.addLayout(header_row)

        self.today_heading = QLabel("Today's Compulsory Work")
        self.today_heading.setObjectName("SectionHeading")
        layout.addWidget(self.today_heading)

        self.today_scroll = QScrollArea()
        self.today_scroll.setWidgetResizable(True)
        self.today_container = QWidget()
        self.today_list_layout = QVBoxLayout(self.today_container)
        self.today_list_layout.setContentsMargins(0, 0, 0, 0)
        self.today_list_layout.setSpacing(10)
        self.today_scroll.setWidget(self.today_container)
        layout.addWidget(self.today_scroll, stretch=1)

        # Compact Bottom Command Bar + Expandable Chat Drawer
        assistant_wrapper = QVBoxLayout()
        assistant_wrapper.setSpacing(0)

        self.chat_drawer = QFrame()
        self.chat_drawer.setObjectName("ChatDrawer")
        self.chat_drawer.setVisible(False)
        drawer_layout = QVBoxLayout(self.chat_drawer)
        drawer_layout.setContentsMargins(16, 12, 16, 12)
        drawer_layout.setSpacing(8)

        drawer_top = QHBoxLayout()
        d_title = QLabel("Adment Assistant")
        d_title.setStyleSheet("font-weight: 600; color: #B83B3A;")
        close_drawer_btn = QPushButton("Hide")
        close_drawer_btn.setObjectName("SecondaryBtn")
        close_drawer_btn.setMaximumWidth(64)
        close_drawer_btn.clicked.connect(lambda: self.chat_drawer.setVisible(False))
        drawer_top.addWidget(d_title)
        drawer_top.addStretch()
        drawer_top.addWidget(close_drawer_btn)
        drawer_layout.addLayout(drawer_top)

        self.chat_history_lbl = QLabel(
            "Hi Jayy! Ask me what you have today, or try:\n"
            "• \"What do I have today?\"\n"
            "• \"Add work\""
        )
        self.chat_history_lbl.setWordWrap(True)
        self.chat_history_lbl.setStyleSheet("color: #4A3F3A; font-size: 13px; padding: 4px 0;")
        drawer_layout.addWidget(self.chat_history_lbl)

        assistant_wrapper.addWidget(self.chat_drawer)

        cmd_bar = QFrame()
        cmd_bar.setObjectName("CommandBarContainer")
        cmd_layout = QHBoxLayout(cmd_bar)
        cmd_layout.setContentsMargins(12, 8, 12, 8)
        cmd_layout.setSpacing(8)

        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("Ask Adment or type a quick command (e.g., 'What is left today?')...")
        self.cmd_input.setStyleSheet("border: none; background: transparent;")
        self.cmd_input.returnPressed.connect(self._handle_local_command)

        mic_btn = QPushButton("Mic")
        mic_btn.setObjectName("SecondaryBtn")
        mic_btn.setToolTip("Voice control unlocks in Stage 5")
        mic_btn.clicked.connect(self._on_mic_clicked)

        send_btn = QPushButton("Ask")
        send_btn.setObjectName("PrimaryBtn")
        send_btn.clicked.connect(self._handle_local_command)

        cmd_layout.addWidget(self.cmd_input, stretch=1)
        cmd_layout.addWidget(mic_btn)
        cmd_layout.addWidget(send_btn)
        assistant_wrapper.addWidget(cmd_bar)

        layout.addLayout(assistant_wrapper)
        return page

    # ==========================================================
    # PAGE 1: ALL ACTIVE WORK (EDIT / DELETE)
    # ==========================================================
    def _build_work_manager_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("All Active College Work")
        title.setObjectName("GreetingLabel")
        add_btn = QPushButton("+ Add Work")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._open_add_work_dialog)
        top.addWidget(title)
        top.addStretch()
        top.addWidget(add_btn)
        layout.addLayout(top)

        self.work_scroll = QScrollArea()
        self.work_scroll.setWidgetResizable(True)
        self.work_container = QWidget()
        self.work_list_layout = QVBoxLayout(self.work_container)
        self.work_list_layout.setSpacing(10)
        self.work_scroll.setWidget(self.work_container)
        layout.addWidget(self.work_scroll, stretch=1)
        return page

    # ==========================================================
    # PAGE 2: OFF-DAYS & WORKLOAD REDISTRIBUTION
    # ==========================================================
    def _build_off_days_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(14)

        title = QLabel("Off-Days & Buffer Schedule")
        title.setObjectName("GreetingLabel")
        desc = QLabel(
            "Adment schedules across all 7 days by default while protecting 1 full buffer day before every deadline. "
            "Mark any date below as an Off-Day and Adment will automatically shift work around it."
        )
        desc.setWordWrap(True)
        desc.setObjectName("DateSubLabel")

        picker_row = QHBoxLayout()
        tmrw = get_local_today() + timedelta(days=1)
        self.off_date_edit = QDateEdit(QDate(tmrw.year, tmrw.month, tmrw.day))
        self.off_date_edit.setCalendarPopup(True)
        self.off_date_edit.setDisplayFormat("yyyy-MM-dd")

        self.off_reason_input = QLineEdit()
        self.off_reason_input.setPlaceholderText("Reason (e.g., Sunday rest, travel, college fest)")

        toggle_btn = QPushButton("Toggle Off-Day")
        toggle_btn.setObjectName("PrimaryBtn")
        toggle_btn.clicked.connect(self._on_toggle_off_day)

        picker_row.addWidget(self.off_date_edit)
        picker_row.addWidget(self.off_reason_input, stretch=1)
        picker_row.addWidget(toggle_btn)

        layout.addWidget(title)
        layout.addWidget(desc)
        layout.addLayout(picker_row)

        self.off_days_list_layout = QVBoxLayout()
        layout.addLayout(self.off_days_list_layout)
        layout.addStretch()
        return page

    # ==========================================================
    # PAGE 3: COMPLETED ACADEMIC RECORDS
    # ==========================================================
    def _build_records_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(14)

        title = QLabel("Academic Records (Completed Work)")
        title.setObjectName("GreetingLabel")
        layout.addWidget(title)

        self.records_scroll = QScrollArea()
        self.records_scroll.setWidgetResizable(True)
        self.records_container = QWidget()
        self.records_list_layout = QVBoxLayout(self.records_container)
        self.records_list_layout.setSpacing(10)
        self.records_scroll.setWidget(self.records_container)
        layout.addWidget(self.records_scroll, stretch=1)
        return page

    # ==========================================================
    # PAGE 4: UPCOMING STAGES ROADMAP
    # ==========================================================
    def _build_stage_roadmap_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(12)

        title = QLabel("Scheduled for Upcoming Stages")
        title.setObjectName("GreetingLabel")
        body = QLabel(
            "You are running Stage 2 (Core Scheduling Engine + 12:00 PM & 8:00 PM Reminders).\n\n"
            "• Stage 3: Subjects, Syllabus, CT Revision Planner, Practical Records & Timetable\n"
            "• Stage 4: To Buy, Stationery Inventory, A4 Collage Maker & File Attachments\n"
            "• Stage 5: Full Gemini AI Assistant & Voice Commands"
        )
        body.setStyleSheet("color: #4A3F3A; font-size: 14px; line-height: 1.6;")
        layout.addWidget(title)
        layout.addWidget(body)
        layout.addStretch()
        return page

    # ==========================================================
    # PAGE 5: SETTINGS, REMINDERS & BACKUP / RESTORE
    # ==========================================================
    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 30, 36, 24)
        layout.setSpacing(16)

        title = QLabel("Settings, Reminders & Data Integrity")
        title.setObjectName("GreetingLabel")
        layout.addWidget(title)

        # --- Reminder Schedule Card ---
        rem_card = QFrame()
        rem_card.setObjectName("TaskCard")
        rem_layout = QVBoxLayout(rem_card)
        rem_layout.setContentsMargins(20, 18, 20, 18)
        rem_layout.setSpacing(12)

        rem_heading = QLabel("Daily Desktop Reminders (Local System Time)")
        rem_heading.setObjectName("SectionHeading")
        rem_layout.addWidget(rem_heading)

        self.reminders_enabled_chk = QCheckBox("Enable daily desktop notifications when compulsory work is pending")
        self.reminders_enabled_chk.setChecked(get_setting("reminders_enabled", "1") == "1")
        rem_layout.addWidget(self.reminders_enabled_chk)

        times_row = QHBoxLayout()
        times_row.setSpacing(14)

        m_lbl = QLabel("First Check-In:")
        self.morning_time_edit = QTimeEdit()
        self.morning_time_edit.setDisplayFormat("hh:mm AP")
        m_parts = [int(x) for x in get_setting("morning_reminder", "12:00").split(":")]
        self.morning_time_edit.setTime(QTime(m_parts[0], m_parts[1]))

        e_lbl = QLabel("Evening Check-In:")
        self.evening_time_edit = QTimeEdit()
        self.evening_time_edit.setDisplayFormat("hh:mm AP")
        e_parts = [int(x) for x in get_setting("evening_reminder", "20:00").split(":")]
        self.evening_time_edit.setTime(QTime(e_parts[0], e_parts[1]))

        times_row.addWidget(m_lbl)
        times_row.addWidget(self.morning_time_edit)
        times_row.addSpacing(12)
        times_row.addWidget(e_lbl)
        times_row.addWidget(self.evening_time_edit)
        times_row.addStretch()
        rem_layout.addLayout(times_row)

        rem_btn_row = QHBoxLayout()
        save_rem_btn = QPushButton("Save Reminder Times")
        save_rem_btn.setObjectName("PrimaryBtn")
        save_rem_btn.clicked.connect(self._on_save_reminder_settings)

        test_rem_btn = QPushButton("Test Reminder Now")
        test_rem_btn.setObjectName("SecondaryBtn")
        test_rem_btn.clicked.connect(self._on_test_reminder)

        rem_btn_row.addWidget(save_rem_btn)
        rem_btn_row.addWidget(test_rem_btn)
        rem_btn_row.addStretch()
        rem_layout.addLayout(rem_btn_row)

        layout.addWidget(rem_card)

        # --- Database Backup Card ---
        db_card = QFrame()
        db_card.setObjectName("TaskCard")
        db_layout = QVBoxLayout(db_card)
        db_layout.setContentsMargins(20, 18, 20, 18)
        db_layout.setSpacing(12)

        db_heading = QLabel("Local Database & Backups")
        db_heading.setObjectName("SectionHeading")
        db_layout.addWidget(db_heading)

        info = QLabel(f"Database file: {DB_PATH}\nAutomatic daily backups are saved in data/backups/.")
        info.setObjectName("DateSubLabel")
        db_layout.addWidget(info)

        btn_row = QHBoxLayout()
        backup_btn = QPushButton("Create Manual Backup Now")
        backup_btn.setObjectName("PrimaryBtn")
        backup_btn.clicked.connect(self._on_manual_backup)

        restore_btn = QPushButton("Restore from Backup...")
        restore_btn.setObjectName("SecondaryBtn")
        restore_btn.clicked.connect(self._on_restore_backup)

        btn_row.addWidget(backup_btn)
        btn_row.addWidget(restore_btn)
        btn_row.addStretch()
        db_layout.addLayout(btn_row)

        layout.addWidget(db_card)
        layout.addStretch()
        return page

    # ==========================================================
    # NAVIGATION & DATA REFRESH
    # ==========================================================
    def _switch_page(self, index: int, clicked_btn: QPushButton):
        self.stack.setCurrentIndex(index)
        for b in self.nav_buttons:
            b.setProperty("active", "true" if b is clicked_btn else "false")
            b.style().unpolish(b)
            b.style().polish(b)
        self.refresh_all()

    def refresh_all(self):
        today = get_local_today()
        hour = datetime.now().hour
        salutation = "Good morning" if hour < 12 else ("Good afternoon" if hour < 17 else "Good evening")
        self.greeting_lbl.setText(f"{salutation}, Jayy")
        self.date_lbl.setText(today.strftime("%A, %d %B %Y  •  Local System Time"))

        self._render_today_tasks()
        self._render_active_work()
        self._render_off_days()
        self._render_records()

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _render_today_tasks(self):
        self._clear_layout(self.today_list_layout)
        tasks = get_today_tasks()

        if not tasks:
            self.today_list_layout.addStretch()
            self.today_list_layout.addWidget(
                BunnyRewardWidget(full_celebration=self.celebrate_parent_completion)
            )
            self.today_list_layout.addStretch()
            self.celebrate_parent_completion = False
            return

        all_done = all(bool(t["is_completed"]) for t in tasks)
        for t in tasks:
            card = DailyTaskCard(t, self._on_daily_progress_changed)
            self.today_list_layout.addWidget(card)

        if all_done:
            self.today_list_layout.addSpacing(12)
            self.today_list_layout.addWidget(
                BunnyRewardWidget(full_celebration=self.celebrate_parent_completion)
            )
            self.celebrate_parent_completion = False

        self.today_list_layout.addStretch()

    def _on_daily_progress_changed(self, daily_id: int, new_units: int, mark_done: bool):
        parent_finished = update_daily_progress(daily_id, new_units, mark_full_done=mark_done)
        if parent_finished:
            self.celebrate_parent_completion = True
        self.refresh_all()

    def _render_active_work(self):
        self._clear_layout(self.work_list_layout)
        works = get_active_work()
        if not works:
            empty = QLabel("No active assignments right now. Click '+ Add Work' to schedule something.")
            empty.setObjectName("DateSubLabel")
            self.work_list_layout.addWidget(empty)
            self.work_list_layout.addStretch()
            return

        for w in works:
            card = QFrame()
            card.setObjectName("TaskCard")
            row = QHBoxLayout(card)
            row.setContentsMargins(16, 12, 16, 12)

            info = QVBoxLayout()
            t_lbl = QLabel(f"{w['title']}  [{w['category']}]")
            t_lbl.setObjectName("TaskTitle")
            m_lbl = QLabel(
                f"Subject: {w.get('subject') or 'General'}  •  "
                f"Deadline: {w['submission_date']}  •  "
                f"Progress: {w['completed_units']}/{w['total_units']} {w['unit_label']}"
            )
            m_lbl.setObjectName("TaskMeta")
            info.addWidget(t_lbl)
            info.addWidget(m_lbl)
            row.addLayout(info, stretch=1)

            edit_btn = QPushButton("Edit")
            edit_btn.setObjectName("SecondaryBtn")
            edit_btn.clicked.connect(lambda checked=False, wid=w["id"]: self._open_edit_work_dialog(wid))

            del_btn = QPushButton("Delete")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda checked=False, wid=w["id"]: self._delete_work(wid))

            row.addWidget(edit_btn)
            row.addWidget(del_btn)
            self.work_list_layout.addWidget(card)

        self.work_list_layout.addStretch()

    def _render_off_days(self):
        self._clear_layout(self.off_days_list_layout)
        days = get_off_days()
        if not days:
            lbl = QLabel("No off-days marked yet.")
            lbl.setObjectName("DateSubLabel")
            self.off_days_list_layout.addWidget(lbl)
            return

        for d in days:
            row = QHBoxLayout()
            lbl = QLabel(f"• {d['off_date']} — {d.get('reason') or 'Off Day'}")
            rem = QPushButton("Remove")
            rem.setObjectName("DangerBtn")
            rem.clicked.connect(lambda checked=False, dt=d["off_date"]: self._remove_off_day(dt))
            row.addWidget(lbl)
            row.addStretch()
            row.addWidget(rem)
            self.off_days_list_layout.addLayout(row)

    def _render_records(self):
        self._clear_layout(self.records_list_layout)
        recs = get_academic_records()
        if not recs:
            lbl = QLabel("Completed assignments will automatically appear here.")
            lbl.setObjectName("DateSubLabel")
            self.records_list_layout.addWidget(lbl)
            self.records_list_layout.addStretch()
            return

        for r in recs:
            card = QFrame()
            card.setObjectName("TaskCard")
            col = QVBoxLayout(card)
            col.setContentsMargins(16, 12, 16, 12)
            t = QLabel(f"{r['title']} ({r['category']})")
            t.setObjectName("TaskTitle")
            m = QLabel(
                f"Subject: {r.get('subject') or 'General'}  •  "
                f"Completed on {r['final_completion_date']} (Deadline: {r['original_deadline']})  •  "
                f"{r['total_units']} {r['unit_label']}"
            )
            m.setObjectName("TaskMeta")
            col.addWidget(t)
            col.addWidget(m)
            self.records_list_layout.addWidget(card)

        self.records_list_layout.addStretch()

    # ==========================================================
    # DIALOGS, SETTINGS & LOCAL COMMAND BAR ACTIONS
    # ==========================================================
    def _open_add_work_dialog(self):
        dlg = AddWorkDialog(parent=self)
        if dlg.exec():
            add_work_item(dlg.get_data())
            rebuild_schedule()
            self.refresh_all()

    def _open_edit_work_dialog(self, work_id: int):
        w = get_work_by_id(work_id)
        if not w:
            return
        dlg = AddWorkDialog(existing_work=w, parent=self)
        if dlg.exec():
            update_work_item(work_id, dlg.get_data())
            rebuild_schedule()
            self.refresh_all()

    def _delete_work(self, work_id: int):
        reply = QMessageBox.question(
            self, "Delete Work", "Delete this work item and remove its scheduled daily goals?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            delete_work_item(work_id)
            rebuild_schedule()
            self.refresh_all()

    def _on_toggle_off_day(self):
        d_str = self.off_date_edit.date().toString("yyyy-MM-dd")
        reason = self.off_reason_input.text().strip() or "Off Day"
        toggle_off_day(d_str, reason)
        self.off_reason_input.clear()
        rebuild_schedule()
        self.refresh_all()

    def _remove_off_day(self, d_str: str):
        toggle_off_day(d_str)
        rebuild_schedule()
        self.refresh_all()

    def _on_save_reminder_settings(self):
        enabled = "1" if self.reminders_enabled_chk.isChecked() else "0"
        m_str = self.morning_time_edit.time().toString("HH:mm")
        e_str = self.evening_time_edit.time().toString("HH:mm")
        set_setting("reminders_enabled", enabled)
        set_setting("morning_reminder", m_str)
        set_setting("evening_reminder", e_str)
        QMessageBox.information(
            self,
            "Reminder Settings Saved",
            f"Reminders {'enabled' if enabled == '1' else 'paused'}.\n"
            f"First Check-In: {self.morning_time_edit.time().toString('hh:mm AP')}\n"
            f"Evening Check-In: {self.evening_time_edit.time().toString('hh:mm AP')}"
        )

    def _on_test_reminder(self):
        if self.reminder_engine:
            self.reminder_engine.send_test_reminder()
        else:
            QMessageBox.information(self, "Test", "Reminder engine is active.")

    def _on_manual_backup(self):
        dest = create_manual_backup()
        QMessageBox.information(self, "Backup Created", f"Database backed up to:\n{dest}")

    def _on_restore_backup(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Backup File", str(DB_PATH.parent), "SQLite DB (*.db)")
        if path:
            shutil.copy2(path, DB_PATH)
            rebuild_schedule()
            self.refresh_all()
            QMessageBox.information(self, "Restored", "Database restored successfully.")

    def _on_mic_clicked(self):
        self.chat_drawer.setVisible(True)
        self.chat_history_lbl.setText(
            "Voice input is scheduled for Stage 5 once our core scheduling and reminders are rock-solid. "
            "For now, type any command below!"
        )

    def _handle_local_command(self):
        text = self.cmd_input.text().strip()
        if not text:
            return
        self.cmd_input.clear()
        self.chat_drawer.setVisible(True)
        low = text.lower()

        if "today" in low or "left" in low or "what do i have" in low:
            tasks = get_today_tasks()
            pending = [t for t in tasks if not t["is_completed"]]
            if not pending:
                self.chat_history_lbl.setText("You have finished all compulsory work for today, Jayy!")
            else:
                lines = [
                    f"• {t['title']}: {t['planned_units'] - t['daily_completed']} {t['unit_label']} remaining today (Due {t['submission_date']})"
                    for t in pending
                ]
                self.chat_history_lbl.setText("Here is what's on your plate today, Jayy:\n" + "\n".join(lines))
        elif "add" in low:
            self.chat_history_lbl.setText("Opening the Add Work form for you, Jayy...")
            self._open_add_work_dialog()
        else:
            self.chat_history_lbl.setText(
                f"You asked: \"{text}\"\n"
                "Offline Stage 2 rule-based commands active! Try asking \"What do I have today?\" or \"Add work\". "
                "Full Gemini AI natural-language actions unlock in Stage 5."
            )