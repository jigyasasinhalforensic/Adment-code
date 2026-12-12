from datetime import datetime, timedelta
from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QLineEdit, QComboBox, QSpinBox, QDateEdit, QTextEdit,
    QPushButton, QMessageBox
)
from scheduler import CATEGORY_CONFIG
from database import get_local_today


class AddWorkDialog(QDialog):
    """Dynamic category-adaptive form for adding or editing college work."""

    def __init__(self, existing_work: dict | None = None, parent=None):
        super().__init__(parent)
        self.existing_work = existing_work
        self.setWindowTitle("Edit Work" if existing_work else "Add College Work")
        self.setMinimumWidth(480)
        self._build_ui()

        if existing_work:
            self._populate(existing_work)
        else:
            self._on_category_changed(self.category_combo.currentText())

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 24, 24, 24)

        heading = QLabel("Edit College Work" if self.existing_work else "Add New College Work")
        heading.setStyleSheet("font-size: 18px; font-weight: 700; color: #B83B3A;")
        layout.addWidget(heading)

        self.form = QFormLayout()
        self.form.setSpacing(10)

        # 1. Category Dropdown
        self.category_combo = QComboBox()
        self.category_combo.addItems(list(CATEGORY_CONFIG.keys()))
        self.category_combo.currentTextChanged.connect(self._on_category_changed)
        self.form.addRow("Category *", self.category_combo)

        # 2. Title
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("e.g., Dermatoglyphics Ridge Pattern Assignment")
        self.form.addRow("Title *", self.title_input)

        # 3. Subject (shown only for Academic categories)
        self.subject_label = QLabel("Subject")
        self.subject_input = QLineEdit()
        self.subject_input.setPlaceholderText("e.g., Forensic Biology")
        self.form.addRow(self.subject_label, self.subject_input)

        # 4. Date Assigned & Submission Date
        today = get_local_today()
        self.assigned_date = QDateEdit(QDate(today.year, today.month, today.day))
        self.assigned_date.setCalendarPopup(True)
        self.assigned_date.setDisplayFormat("yyyy-MM-dd")
        self.form.addRow("Date Assigned", self.assigned_date)

        default_sub = today + timedelta(days=3)
        self.submission_date = QDateEdit(QDate(default_sub.year, default_sub.month, default_sub.day))
        self.submission_date.setCalendarPopup(True)
        self.submission_date.setDisplayFormat("yyyy-MM-dd")
        self.form.addRow("Submission Date *", self.submission_date)

        # 5. Total Workload + Unit Label
        workload_row = QHBoxLayout()
        self.units_spin = QSpinBox()
        self.units_spin.setRange(1, 500)
        self.units_spin.setValue(5)

        self.unit_label_input = QLineEdit("pages")
        self.unit_label_input.setMaximumWidth(150)

        workload_row.addWidget(self.units_spin)
        workload_row.addWidget(self.unit_label_input)
        self.form.addRow("Total Workload *", workload_row)

        # 6. Optional Materials & Instructions
        self.materials_input = QLineEdit()
        self.materials_input.setPlaceholderText("Optional: e.g., A4 ruled sheets, black gel pen, printed diagrams")
        self.form.addRow("Materials Required", self.materials_input)

        self.instructions_input = QTextEdit()
        self.instructions_input.setPlaceholderText("Optional instructions, minimum requirements, or notes...")
        self.instructions_input.setMaximumHeight(85)
        self.form.addRow("Instructions / Notes", self.instructions_input)

        layout.addLayout(self.form)

        # 7. Cancel / Save Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save & Schedule")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _on_category_changed(self, category: str):
        """Adapts visible fields, default units, and homework deadline automatically."""
        cfg = CATEGORY_CONFIG.get(category, {"group": "Academic", "unit": "units", "weight": 1.0})
        is_academic = cfg["group"] == "Academic"

        self.subject_label.setVisible(is_academic)
        self.subject_input.setVisible(is_academic)

        if not self.existing_work:
            self.unit_label_input.setText(cfg["unit"])
            if category == "Homework":
                tmrw = get_local_today() + timedelta(days=1)
                self.submission_date.setDate(QDate(tmrw.year, tmrw.month, tmrw.day))

    def _populate(self, w: dict):
        """Fills the form when editing an existing task."""
        idx = self.category_combo.findText(w["category"])
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        self.title_input.setText(w["title"])
        self.subject_input.setText(w.get("subject") or "")

        a_d = datetime.strptime(w["date_assigned"], "%Y-%m-%d").date()
        s_d = datetime.strptime(w["submission_date"], "%Y-%m-%d").date()
        self.assigned_date.setDate(QDate(a_d.year, a_d.month, a_d.day))
        self.submission_date.setDate(QDate(s_d.year, s_d.month, s_d.day))

        self.units_spin.setValue(w["total_units"])
        self.unit_label_input.setText(w.get("unit_label") or "units")
        self.materials_input.setText(w.get("materials_required") or "")
        self.instructions_input.setPlainText(w.get("instructions") or "")

    def _on_save(self):
        if not self.title_input.text().strip():
            QMessageBox.warning(self, "Missing Title", "Please enter a title for this work.")
            return

        a_str = self.assigned_date.date().toString("yyyy-MM-dd")
        s_str = self.submission_date.date().toString("yyyy-MM-dd")
        if s_str < a_str:
            QMessageBox.warning(self, "Invalid Dates", "Submission date cannot be earlier than the date assigned.")
            return

        self.accept()

    def get_data(self) -> dict:
        """Packages the filled form into a clean Python dictionary for database.py."""
        category = self.category_combo.currentText()
        cfg = CATEGORY_CONFIG.get(category, {"group": "Academic", "unit": "units", "weight": 1.0})
        return {
            "title": self.title_input.text().strip(),
            "work_group": cfg["group"],
            "category": category,
            "subject": self.subject_input.text().strip() if cfg["group"] == "Academic" else None,
            "date_assigned": self.assigned_date.date().toString("yyyy-MM-dd"),
            "submission_date": self.submission_date.date().toString("yyyy-MM-dd"),
            "total_units": self.units_spin.value(),
            "unit_label": self.unit_label_input.text().strip() or cfg["unit"],
            "workload_weight": cfg["weight"],
            "materials_required": self.materials_input.text().strip(),
            "instructions": self.instructions_input.toPlainText().strip(),
            "description": self.instructions_input.toPlainText().strip(),
        }