from datetime import timedelta
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QLineEdit, QSpinBox, QFrame, QScrollArea, QCheckBox,
    QDateEdit, QMessageBox
)
from database import (
    get_local_today, add_subject, get_subjects, delete_subject,
    add_syllabus_topic, get_syllabus_topics, toggle_syllabus_topic,
    delete_syllabus_topic, add_work_item
)
from scheduler import rebuild_schedule


class SubjectsPage(QWidget):
    """Subjects, Syllabus Progress Tracker & 1-Click CT Revision Planner."""

    def __init__(self, on_schedule_changed=None, parent=None):
        super().__init__(parent)
        self.on_schedule_changed = on_schedule_changed
        self.selected_subject_id: int | None = None
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 30, 36, 24)
        root.setSpacing(16)

        # Page Header
        title = QLabel("Subjects & Syllabus")
        title.setObjectName("GreetingLabel")
        sub = QLabel(
            "Track your semester subjects, check off syllabus topics as you study, "
            "and push unstudied topics straight into your CT Revision schedule."
        )
        sub.setObjectName("DateSubLabel")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        # Split Workspace: Left = Subjects List, Right = Selected Subject Syllabus
        columns = QHBoxLayout()
        columns.setSpacing(18)

        # ---------------- LEFT CARD: SUBJECTS ----------------
        left_card = QFrame()
        left_card.setObjectName("TaskCard")
        left_card.setFixedWidth(330)
        left_col = QVBoxLayout(left_card)
        left_col.setContentsMargins(18, 18, 18, 18)
        left_col.setSpacing(10)

        s_heading = QLabel("Your Subjects")
        s_heading.setObjectName("SectionHeading")
        left_col.addWidget(s_heading)

        self.subj_name_input = QLineEdit()
        self.subj_name_input.setPlaceholderText("Subject Name (e.g., Forensic Biology)")

        code_cred_row = QHBoxLayout()
        self.subj_code_input = QLineEdit()
        self.subj_code_input.setPlaceholderText("Code (optional)")
        self.subj_credits_spin = QSpinBox()
        self.subj_credits_spin.setRange(1, 10)
        self.subj_credits_spin.setValue(4)
        self.subj_credits_spin.setPrefix("Credits: ")
        code_cred_row.addWidget(self.subj_code_input)
        code_cred_row.addWidget(self.subj_credits_spin)

        self.subj_prof_input = QLineEdit()
        self.subj_prof_input.setPlaceholderText("Professor Name (optional)")

        add_subj_btn = QPushButton("+ Add Subject")
        add_subj_btn.setObjectName("PrimaryBtn")
        add_subj_btn.clicked.connect(self._on_add_subject)

        left_col.addWidget(self.subj_name_input)
        left_col.addLayout(code_cred_row)
        left_col.addWidget(self.subj_prof_input)
        left_col.addWidget(add_subj_btn)

        self.subjects_scroll = QScrollArea()
        self.subjects_scroll.setWidgetResizable(True)
        self.subjects_container = QWidget()
        self.subjects_list_layout = QVBoxLayout(self.subjects_container)
        self.subjects_list_layout.setContentsMargins(0, 6, 0, 0)
        self.subjects_list_layout.setSpacing(8)
        self.subjects_scroll.setWidget(self.subjects_container)
        left_col.addWidget(self.subjects_scroll, stretch=1)

        columns.addWidget(left_card)

        # ---------------- RIGHT CARD: SYLLABUS & CT PLANNER ----------------
        right_card = QFrame()
        right_card.setObjectName("TaskCard")
        right_col = QVBoxLayout(right_card)
        right_col.setContentsMargins(20, 18, 20, 18)
        right_col.setSpacing(12)

        self.active_subj_title = QLabel("Select or add a subject on the left")
        self.active_subj_title.setObjectName("SectionHeading")
        self.active_subj_meta = QLabel("")
        self.active_subj_meta.setObjectName("DateSubLabel")
        right_col.addWidget(self.active_subj_title)
        right_col.addWidget(self.active_subj_meta)

        # Add Topic Row
        topic_row = QHBoxLayout()
        self.unit_input = QLineEdit()
        self.unit_input.setPlaceholderText("Unit (e.g., Unit 1)")
        self.unit_input.setMaximumWidth(120)

        self.topic_input = QLineEdit()
        self.topic_input.setPlaceholderText("Topic title (e.g., Bloodstain Pattern Analysis)")
        self.topic_input.returnPressed.connect(self._on_add_topic)

        self.add_topic_btn = QPushButton("+ Add Topic")
        self.add_topic_btn.setObjectName("PrimaryBtn")
        self.add_topic_btn.clicked.connect(self._on_add_topic)

        topic_row.addWidget(self.unit_input)
        topic_row.addWidget(self.topic_input, stretch=1)
        topic_row.addWidget(self.add_topic_btn)
        right_col.addLayout(topic_row)

        # Topics Scroll Area
        self.topics_scroll = QScrollArea()
        self.topics_scroll.setWidgetResizable(True)
        self.topics_container = QWidget()
        self.topics_list_layout = QVBoxLayout(self.topics_container)
        self.topics_list_layout.setContentsMargins(0, 4, 0, 4)
        self.topics_list_layout.setSpacing(8)
        self.topics_scroll.setWidget(self.topics_container)
        right_col.addWidget(self.topics_scroll, stretch=1)

        # CT Revision Quick-Scheduler Bar
        ct_bar = QFrame()
        ct_bar.setStyleSheet("background-color: #FAF6F0; border: 1px solid #E3D9C8; border-radius: 10px;")
        ct_layout = QHBoxLayout(ct_bar)
        ct_layout.setContentsMargins(14, 10, 14, 10)
        ct_layout.setSpacing(10)

        ct_lbl = QLabel("CT / Exam Date:")
        ct_lbl.setStyleSheet("font-weight: 600;")

        default_ct = get_local_today() + timedelta(days=5)
        self.ct_date_edit = QDateEdit(QDate(default_ct.year, default_ct.month, default_ct.day))
        self.ct_date_edit.setCalendarPopup(True)
        self.ct_date_edit.setDisplayFormat("yyyy-MM-dd")

        self.schedule_ct_btn = QPushButton("Schedule CT Revision")
        self.schedule_ct_btn.setObjectName("PrimaryBtn")
        self.schedule_ct_btn.setToolTip("Creates a CT Revision task from your unstudied topics")
        self.schedule_ct_btn.clicked.connect(self._on_schedule_ct)

        ct_layout.addWidget(ct_lbl)
        ct_layout.addWidget(self.ct_date_edit)
        ct_layout.addStretch()
        ct_layout.addWidget(self.schedule_ct_btn)
        right_col.addWidget(ct_bar)

        columns.addWidget(right_card, stretch=1)
        root.addLayout(columns, stretch=1)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def refresh(self):
        subjects = get_subjects()
        if subjects and (self.selected_subject_id is None or not any(s["id"] == self.selected_subject_id for s in subjects)):
            self.selected_subject_id = subjects[0]["id"]
        elif not subjects:
            self.selected_subject_id = None

        self._render_subjects(subjects)
        self._render_topics(subjects)

    def _render_subjects(self, subjects: list[dict]):
        self._clear_layout(self.subjects_list_layout)
        if not subjects:
            empty = QLabel("No subjects added yet.")
            empty.setObjectName("DateSubLabel")
            self.subjects_list_layout.addWidget(empty)
            self.subjects_list_layout.addStretch()
            return

        for s in subjects:
            is_selected = s["id"] == self.selected_subject_id
            row = QHBoxLayout()
            row.setSpacing(6)

            btn = QPushButton(f"{s['name']}" + (f" ({s['code']})" if s.get("code") else ""))
            btn.setObjectName("NavBtn")
            btn.setProperty("active", "true" if is_selected else "false")
            btn.clicked.connect(lambda checked=False, sid=s["id"]: self._select_subject(sid))

            del_btn = QPushButton("×")
            del_btn.setObjectName("DangerBtn")
            del_btn.setFixedWidth(28)
            del_btn.setToolTip("Delete subject")
            del_btn.clicked.connect(lambda checked=False, sid=s["id"]: self._on_delete_subject(sid))

            row.addWidget(btn, stretch=1)
            row.addWidget(del_btn)
            self.subjects_list_layout.addLayout(row)

        self.subjects_list_layout.addStretch()

    def _render_topics(self, subjects: list[dict]):
        self._clear_layout(self.topics_list_layout)
        has_subj = self.selected_subject_id is not None
        self.add_topic_btn.setEnabled(has_subj)
        self.schedule_ct_btn.setEnabled(has_subj)

        if not has_subj:
            self.active_subj_title.setText("No Subject Selected")
            self.active_subj_meta.setText("Add a subject on the left to start building its syllabus.")
            return

        subj = next(s for s in subjects if s["id"] == self.selected_subject_id)
        topics = get_syllabus_topics(subj["id"])
        studied_count = sum(1 for t in topics if t["is_studied"])

        self.active_subj_title.setText(subj["name"])
        meta_parts = [f"{studied_count}/{len(topics)} topics studied"]
        if subj.get("code"):
            meta_parts.insert(0, f"Code: {subj['code']}")
        if subj.get("professor"):
            meta_parts.append(f"Prof. {subj['professor']}")
        self.active_subj_meta.setText("  •  ".join(meta_parts))

        if not topics:
            empty = QLabel("No syllabus topics added for this subject yet.")
            empty.setObjectName("DateSubLabel")
            self.topics_list_layout.addWidget(empty)
            self.topics_list_layout.addStretch()
            return

        for t in topics:
            row_frame = QFrame()
            row_frame.setStyleSheet("background-color: #FAF6F0; border: 1px solid #E5DCCB; border-radius: 8px;")
            r_layout = QHBoxLayout(row_frame)
            r_layout.setContentsMargins(12, 8, 12, 8)

            chk = QCheckBox()
            chk.setChecked(bool(t["is_studied"]))
            chk.stateChanged.connect(
                lambda state, tid=t["id"]: self._on_toggle_topic(tid, state == Qt.Checked.value)
            )

            unit_pill = QLabel(t["unit_name"])
            unit_pill.setObjectName("BadgePill")

            lbl = QLabel(t["topic_title"])
            if t["is_studied"]:
                lbl.setStyleSheet("color: #8E827A; text-decoration: line-through;")

            del_btn = QPushButton("Remove")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda checked=False, tid=t["id"]: self._on_delete_topic(tid))

            r_layout.addWidget(chk)
            r_layout.addWidget(unit_pill)
            r_layout.addWidget(lbl, stretch=1)
            r_layout.addWidget(del_btn)
            self.topics_list_layout.addWidget(row_frame)

        self.topics_list_layout.addStretch()

    def _select_subject(self, subject_id: int):
        self.selected_subject_id = subject_id
        self.refresh()

    def _on_add_subject(self):
        name = self.subj_name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Name", "Please enter a subject name.")
            return
        add_subject(
            name=name,
            code=self.subj_code_input.text(),
            professor=self.subj_prof_input.text(),
            credits=self.subj_credits_spin.value(),
        )
        self.subj_name_input.clear()
        self.subj_code_input.clear()
        self.subj_prof_input.clear()
        self.refresh()

    def _on_delete_subject(self, subject_id: int):
        reply = QMessageBox.question(
            self, "Delete Subject", "Remove this subject and all its syllabus topics?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            delete_subject(subject_id)
            self.refresh()

    def _on_add_topic(self):
        if self.selected_subject_id is None:
            return
        title = self.topic_input.text().strip()
        if not title:
            return
        unit = self.unit_input.text().strip() or "Unit 1"
        add_syllabus_topic(self.selected_subject_id, unit, title)
        self.topic_input.clear()
        self.refresh()

    def _on_toggle_topic(self, topic_id: int, is_studied: bool):
        toggle_syllabus_topic(topic_id, is_studied)
        self.refresh()

    def _on_delete_topic(self, topic_id: int):
        delete_syllabus_topic(topic_id)
        self.refresh()

    def _on_schedule_ct(self):
        if self.selected_subject_id is None:
            return
        subjects = get_subjects()
        subj = next(s for s in subjects if s["id"] == self.selected_subject_id)
        topics = get_syllabus_topics(subj["id"])
        unstudied = [t for t in topics if not t["is_studied"]]

        if not unstudied:
            QMessageBox.information(
                self, "All Topics Studied",
                f"Every topic in {subj['name']} is already marked studied!"
            )
            return

        today_str = get_local_today().strftime("%Y-%m-%d")
        ct_str = self.ct_date_edit.date().toString("yyyy-MM-dd")
        if ct_str < today_str:
            QMessageBox.warning(self, "Invalid Date", "CT date cannot be in the past.")
            return

        topic_summary = ", ".join(t["topic_title"] for t in unstudied[:5])
        add_work_item({
            "title": f"{subj['name']} — CT Revision",
            "work_group": "Academic",
            "category": "Class Test (CT)",
            "subject": subj["name"],
            "date_assigned": today_str,
            "submission_date": ct_str,
            "total_units": len(unstudied),
            "unit_label": "topics",
            "workload_weight": 1.4,
            "instructions": f"Unstudied syllabus topics: {topic_summary}",
            "description": f"CT Revision covering {len(unstudied)} unstudied topics",
        })
        rebuild_schedule()
        if self.on_schedule_changed:
            self.on_schedule_changed()

        QMessageBox.information(
            self, "CT Revision Scheduled",
            f"Added '{subj['name']} — CT Revision' ({len(unstudied)} topics) due {ct_str}.\n"
            "Adment has automatically distributed your daily revision topics on the Home screen!"
        )