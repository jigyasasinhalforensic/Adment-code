from datetime import timedelta
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QFrame, QScrollArea, QCheckBox,
    QDateEdit, QMessageBox
)
from database import (
    get_local_today, get_subjects, add_practical_record,
    get_practical_records, update_practical_status,
    delete_practical_record, add_work_item
)
from scheduler import rebuild_schedule

RECORD_STATUSES = [
    "Pending Writing",
    "Diagram / Observation Pending",
    "Written - Awaiting Signature",
    "Completed & Signed",
]


class PracticalsPage(QWidget):
    """Practical / Lab Record & Viva Readiness Tracker."""

    def __init__(self, on_schedule_changed=None, parent=None):
        super().__init__(parent)
        self.on_schedule_changed = on_schedule_changed
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 30, 36, 24)
        root.setSpacing(16)

        # Page Header
        title = QLabel("Practical / Lab Records")
        title.setObjectName("GreetingLabel")
        sub = QLabel(
            "Log lab experiments, track record writing and professor signatures, "
            "and mark Viva readiness for every practical."
        )
        sub.setObjectName("DateSubLabel")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        # ---------------- ADD EXPERIMENT CARD ----------------
        form_card = QFrame()
        form_card.setObjectName("TaskCard")
        form_col = QVBoxLayout(form_card)
        form_col.setContentsMargins(18, 16, 18, 16)
        form_col.setSpacing(10)

        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.subj_combo = QComboBox()
        self.subj_combo.setEditable(True)
        self.subj_combo.setMinimumWidth(190)
        self.subj_combo.lineEdit().setPlaceholderText("Lab Subject...")

        self.exp_num_input = QLineEdit()
        self.exp_num_input.setPlaceholderText("Exp # (e.g., Exp 01)")
        self.exp_num_input.setMaximumWidth(130)

        self.aim_input = QLineEdit()
        self.aim_input.setPlaceholderText("Aim / Title of the experiment...")
        self.aim_input.returnPressed.connect(self._on_add_practical)

        row1.addWidget(self.subj_combo)
        row1.addWidget(self.exp_num_input)
        row1.addWidget(self.aim_input, stretch=1)
        form_col.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(10)

        date_lbl = QLabel("Performed:")
        today = get_local_today()
        self.perf_date_edit = QDateEdit(QDate(today.year, today.month, today.day))
        self.perf_date_edit.setCalendarPopup(True)
        self.perf_date_edit.setDisplayFormat("yyyy-MM-dd")

        status_lbl = QLabel("Initial Status:")
        self.status_combo = QComboBox()
        self.status_combo.addItems(RECORD_STATUSES)

        add_btn = QPushButton("+ Add Practical")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._on_add_practical)

        row2.addWidget(date_lbl)
        row2.addWidget(self.perf_date_edit)
        row2.addSpacing(8)
        row2.addWidget(status_lbl)
        row2.addWidget(self.status_combo)
        row2.addStretch()
        row2.addWidget(add_btn)
        form_col.addLayout(row2)

        root.addWidget(form_card)

        # ---------------- SUMMARY & RECORDS LIST ----------------
        self.summary_lbl = QLabel("Logged Experiments")
        self.summary_lbl.setObjectName("SectionHeading")
        root.addWidget(self.summary_lbl)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, stretch=1)

        # ---------------- BOTTOM SCHEDULER BRIDGE ----------------
        bridge_bar = QFrame()
        bridge_bar.setStyleSheet("background-color: #FFFDF9; border: 1px solid #E3D9C8; border-radius: 10px;")
        b_layout = QHBoxLayout(bridge_bar)
        b_layout.setContentsMargins(16, 10, 16, 10)
        b_layout.setSpacing(10)

        b_lbl = QLabel("Record Submission Date:")
        b_lbl.setStyleSheet("font-weight: 600;")

        default_sub = get_local_today() + timedelta(days=4)
        self.sub_date_edit = QDateEdit(QDate(default_sub.year, default_sub.month, default_sub.day))
        self.sub_date_edit.setCalendarPopup(True)
        self.sub_date_edit.setDisplayFormat("yyyy-MM-dd")

        sched_btn = QPushButton("Schedule Pending Record Writing")
        sched_btn.setObjectName("PrimaryBtn")
        sched_btn.setToolTip("Creates a Practical Record writing task for all unwritten experiments")
        sched_btn.clicked.connect(self._on_schedule_pending_records)

        b_layout.addWidget(b_lbl)
        b_layout.addWidget(self.sub_date_edit)
        b_layout.addStretch()
        b_layout.addWidget(sched_btn)
        root.addWidget(bridge_bar)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def refresh(self):
        # Populate subject dropdown from existing subjects without wiping typed text
        current_text = self.subj_combo.currentText()
        self.subj_combo.blockSignals(True)
        self.subj_combo.clear()
        for s in get_subjects():
            self.subj_combo.addItem(s["name"])
        self.subj_combo.setCurrentText(current_text)
        self.subj_combo.blockSignals(False)

        self._clear_layout(self.list_layout)
        records = get_practical_records()

        signed_count = sum(1 for r in records if r["record_status"] == "Completed & Signed")
        viva_count = sum(1 for r in records if r["viva_ready"])
        self.summary_lbl.setText(
            f"Logged Experiments ({len(records)} total  •  {signed_count} Signed  •  {viva_count} Viva Ready)"
        )

        if not records:
            empty = QLabel("No practical experiments logged yet. Add your first lab experiment above.")
            empty.setObjectName("DateSubLabel")
            self.list_layout.addWidget(empty)
            self.list_layout.addStretch()
            return

        for r in records:
            card = QFrame()
            card.setObjectName("TaskCard")
            if r["record_status"] == "Completed & Signed":
                card.setProperty("completed", "true")

            row = QHBoxLayout(card)
            row.setContentsMargins(16, 12, 16, 12)
            row.setSpacing(12)

            info = QVBoxLayout()
            info.setSpacing(4)

            top = QHBoxLayout()
            exp_pill = QLabel(r["exp_number"])
            exp_pill.setObjectName("BadgePill")

            aim_lbl = QLabel(r["aim"])
            aim_lbl.setObjectName("TaskTitle")

            top.addWidget(exp_pill)
            top.addWidget(aim_lbl)
            top.addStretch()
            info.addLayout(top)

            meta = QLabel(
                f"Subject: {r['subject_name']}  •  Performed: {r.get('date_performed') or 'N/A'}"
            )
            meta.setObjectName("TaskMeta")
            info.addWidget(meta)
            row.addLayout(info, stretch=1)

            # Live Status Dropdown
            st_combo = QComboBox()
            st_combo.addItems(RECORD_STATUSES)
            idx = st_combo.findText(r["record_status"])
            if idx >= 0:
                st_combo.setCurrentIndex(idx)

            # Viva Ready Checkbox
            viva_chk = QCheckBox("Viva Ready")
            viva_chk.setChecked(bool(r["viva_ready"]))

            st_combo.currentTextChanged.connect(
                lambda new_st, rid=r["id"], chk=viva_chk: self._on_update_row(rid, new_st, chk.isChecked())
            )
            viva_chk.stateChanged.connect(
                lambda state, rid=r["id"], cb=st_combo: self._on_update_row(rid, cb.currentText(), state == Qt.Checked.value)
            )

            del_btn = QPushButton("Delete")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda checked=False, rid=r["id"]: self._on_delete_row(rid))

            row.addWidget(st_combo)
            row.addWidget(viva_chk)
            row.addWidget(del_btn)
            self.list_layout.addWidget(card)

        self.list_layout.addStretch()

    def _on_add_practical(self):
        subj = self.subj_combo.currentText().strip()
        exp_num = self.exp_num_input.text().strip()
        aim = self.aim_input.text().strip()

        if not subj or not exp_num or not aim:
            QMessageBox.warning(
                self, "Missing Details",
                "Please fill in the Subject, Experiment Number, and Aim."
            )
            return

        add_practical_record(
            subject_name=subj,
            exp_number=exp_num,
            aim=aim,
            date_performed=self.perf_date_edit.date().toString("yyyy-MM-dd"),
            record_status=self.status_combo.currentText(),
        )
        self.exp_num_input.clear()
        self.aim_input.clear()
        self.refresh()

    def _on_update_row(self, rec_id: int, new_status: str, viva_ready: bool):
        update_practical_status(rec_id, new_status, viva_ready)
        self.refresh()

    def _on_delete_row(self, rec_id: int):
        delete_practical_record(rec_id)
        self.refresh()

    def _on_schedule_pending_records(self):
        records = get_practical_records()
        unwritten = [
            r for r in records
            if r["record_status"] in ("Pending Writing", "Diagram / Observation Pending")
        ]
        if not unwritten:
            QMessageBox.information(
                self, "All Records Written",
                "All logged practical experiments are already written or signed!"
            )
            return

        today_str = get_local_today().strftime("%Y-%m-%d")
        sub_str = self.sub_date_edit.date().toString("yyyy-MM-dd")
        if sub_str < today_str:
            QMessageBox.warning(self, "Invalid Date", "Submission date cannot be in the past.")
            return

        exp_list = ", ".join(f"{r['exp_number']} ({r['subject_name']})" for r in unwritten[:5])
        add_work_item({
            "title": "Complete Pending Practical Records",
            "work_group": "Academic",
            "category": "Practical Record",
            "subject": unwritten[0]["subject_name"] if len({r["subject_name"] for r in unwritten}) == 1 else "Multiple Labs",
            "date_assigned": today_str,
            "submission_date": sub_str,
            "total_units": len(unwritten),
            "unit_label": "experiments",
            "workload_weight": 1.3,
            "instructions": f"Pending records: {exp_list}",
            "description": f"Write and complete diagrams for {len(unwritten)} pending lab experiments",
        })
        rebuild_schedule()
        if self.on_schedule_changed:
            self.on_schedule_changed()

        QMessageBox.information(
            self, "Practical Writing Scheduled",
            f"Added 'Complete Pending Practical Records' ({len(unwritten)} experiments) due {sub_str}.\n"
            "Your daily schedule on the Home screen has been updated!"
        )