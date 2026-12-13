from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QFrame, QScrollArea, QMessageBox
)
from database import (
    get_subjects, add_timetable_slot, get_timetable_slots, delete_timetable_slot
)

DAYS_OF_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
SLOT_TYPES = ["Lecture", "Practical / Lab", "Tutorial", "Seminar", "Self-Study Block"]


class TimetablePage(QWidget):
    """Monday–Saturday College Timetable & Lab Schedule."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_day_filter = "All Days"
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 30, 36, 24)
        root.setSpacing(16)

        # Page Header
        title = QLabel("Weekly Timetable")
        title.setObjectName("GreetingLabel")
        sub = QLabel(
            "Organize your Monday–Saturday lectures, lab sessions, and rooms so you always know what is next."
        )
        sub.setObjectName("DateSubLabel")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        # ---------------- ADD CLASS SLOT CARD ----------------
        form_card = QFrame()
        form_card.setObjectName("TaskCard")
        form_col = QVBoxLayout(form_card)
        form_col.setContentsMargins(18, 16, 18, 16)
        form_col.setSpacing(10)

        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.day_combo = QComboBox()
        self.day_combo.addItems(DAYS_OF_WEEK)
        today_name = datetime.now().strftime("%A")
        if today_name in DAYS_OF_WEEK:
            self.day_combo.setCurrentText(today_name)

        self.time_input = QLineEdit()
        self.time_input.setPlaceholderText("Time (e.g., 09:30 - 10:30)")
        self.time_input.setMaximumWidth(175)

        self.subj_combo = QComboBox()
        self.subj_combo.setEditable(True)
        self.subj_combo.setMinimumWidth(200)
        self.subj_combo.lineEdit().setPlaceholderText("Subject...")

        self.type_combo = QComboBox()
        self.type_combo.addItems(SLOT_TYPES)

        self.room_input = QLineEdit()
        self.room_input.setPlaceholderText("Room / Lab (optional)")
        self.room_input.setMaximumWidth(155)
        self.room_input.returnPressed.connect(self._on_add_slot)

        add_btn = QPushButton("+ Add Class")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._on_add_slot)

        row1.addWidget(self.day_combo)
        row1.addWidget(self.time_input)
        row1.addWidget(self.subj_combo, stretch=1)
        row1.addWidget(self.type_combo)
        row1.addWidget(self.room_input)
        row1.addWidget(add_btn)
        form_col.addLayout(row1)

        root.addWidget(form_card)

        # ---------------- DAY FILTER PILLS ----------------
        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)
        self.filter_buttons: list[QPushButton] = []

        for label in ["All Days"] + DAYS_OF_WEEK:
            btn = QPushButton(label)
            btn.setObjectName("SecondaryBtn")
            btn.clicked.connect(lambda checked=False, d=label: self._set_day_filter(d))
            filter_row.addWidget(btn)
            self.filter_buttons.append(btn)

        filter_row.addStretch()
        root.addLayout(filter_row)

        # ---------------- TIMETABLE SLOTS SCROLL AREA ----------------
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(12)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, stretch=1)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _set_day_filter(self, day_label: str):
        self.selected_day_filter = day_label
        self.refresh()

    def refresh(self):
        # Populate subject dropdown without overwriting typed text
        current_text = self.subj_combo.currentText()
        self.subj_combo.blockSignals(True)
        self.subj_combo.clear()
        for s in get_subjects():
            self.subj_combo.addItem(s["name"])
        self.subj_combo.setCurrentText(current_text)
        self.subj_combo.blockSignals(False)

        # Highlight active day filter pill
        for btn in self.filter_buttons:
            if btn.text() == self.selected_day_filter:
                btn.setStyleSheet(
                    "background-color: #B83B3A; color: #FAF6F0; border: none; "
                    "border-radius: 8px; padding: 8px 14px; font-weight: 600;"
                )
            else:
                btn.setStyleSheet("")

        self._clear_layout(self.list_layout)
        today_name = datetime.now().strftime("%A")

        days_to_show = DAYS_OF_WEEK if self.selected_day_filter == "All Days" else [self.selected_day_filter]
        any_slots_shown = False

        for day in days_to_show:
            slots = get_timetable_slots(day)
            if not slots and self.selected_day_filter == "All Days":
                continue

            any_slots_shown = True
            day_card = QFrame()
            day_card.setObjectName("TaskCard")
            d_col = QVBoxLayout(day_card)
            d_col.setContentsMargins(18, 14, 18, 14)
            d_col.setSpacing(8)

            header_text = f"{day}  (Today)" if day == today_name else day
            d_heading = QLabel(header_text)
            d_heading.setObjectName("SectionHeading")
            if day == today_name:
                d_heading.setStyleSheet("color: #B83B3A; font-size: 16px; font-weight: 700;")
            d_col.addWidget(d_heading)

            if not slots:
                empty_day = QLabel(f"No classes scheduled for {day}.")
                empty_day.setObjectName("DateSubLabel")
                d_col.addWidget(empty_day)
            else:
                for sl in slots:
                    row = QHBoxLayout()
                    row.setSpacing(10)

                    time_lbl = QLabel(sl["time_slot"])
                    time_lbl.setStyleSheet("font-weight: 600; color: #2C2522; min-width: 120px;")

                    type_pill = QLabel(sl["slot_type"])
                    type_pill.setObjectName("BadgePill")

                    subj_lbl = QLabel(sl["subject_name"])
                    subj_lbl.setObjectName("TaskTitle")

                    room_text = f"Room: {sl['room']}" if sl.get("room") else ""
                    room_lbl = QLabel(room_text)
                    room_lbl.setObjectName("TaskMeta")

                    del_btn = QPushButton("Remove")
                    del_btn.setObjectName("DangerBtn")
                    del_btn.clicked.connect(lambda checked=False, sid=sl["id"]: self._on_delete_slot(sid))

                    row.addWidget(time_lbl)
                    row.addWidget(type_pill)
                    row.addWidget(subj_lbl, stretch=1)
                    row.addWidget(room_lbl)
                    row.addWidget(del_btn)
                    d_col.addLayout(row)

            self.list_layout.addWidget(day_card)

        if not any_slots_shown:
            empty = QLabel("Your timetable is empty right now. Add your first lecture or lab slot above!")
            empty.setObjectName("DateSubLabel")
            self.list_layout.addWidget(empty)

        self.list_layout.addStretch()

    def _on_add_slot(self):
        time_str = self.time_input.text().strip()
        subj = self.subj_combo.currentText().strip()
        if not time_str or not subj:
            QMessageBox.warning(
                self, "Missing Details",
                "Please enter both the Time Slot and Subject."
            )
            return

        add_timetable_slot(
            day_of_week=self.day_combo.currentText(),
            time_slot=time_str,
            subject_name=subj,
            slot_type=self.type_combo.currentText(),
            room=self.room_input.text(),
        )
        self.time_input.clear()
        self.room_input.clear()
        self.refresh()

    def _on_delete_slot(self, slot_id: int):
        delete_timetable_slot(slot_id)
        self.refresh()