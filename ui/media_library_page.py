import math
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QRect
from PySide6.QtGui import QImage, QPainter, QColor, QFont, QPen, QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QFrame, QScrollArea, QFileDialog,
    QMessageBox, QListWidget
)
from database import (
    get_subjects, add_library_file, get_library_files,
    delete_library_file, ATTACHMENTS_DIR
)

# True 300-DPI A4 portrait dimensions in pixels (210mm x 297mm)
A4_WIDTH_PX = 2480
A4_HEIGHT_PX = 3508


class MediaLibraryPage(QWidget):
    """300-DPI A4 Print-Ready Collage Maker & Local File Attachment Vault."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_images: list[str] = []
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 30, 36, 24)
        root.setSpacing(16)

        # Page Header
        title = QLabel("Image & File Library  •  A4 Print Collage Maker")
        title.setObjectName("GreetingLabel")
        sub = QLabel(
            "Combine lab diagrams or evidence photos onto a crisp 300-DPI A4 sheet ready for printing, "
            "or store important PDFs and reference files locally."
        )
        sub.setObjectName("DateSubLabel")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        columns = QHBoxLayout()
        columns.setSpacing(18)

        # ---------------- LEFT CARD: A4 COLLAGE MAKER ----------------
        collage_card = QFrame()
        collage_card.setObjectName("TaskCard")
        c_col = QVBoxLayout(collage_card)
        c_col.setContentsMargins(18, 18, 18, 18)
        c_col.setSpacing(10)

        c_heading = QLabel("A4 Print-Ready Collage Maker (300 DPI)")
        c_heading.setObjectName("SectionHeading")
        c_col.addWidget(c_heading)

        self.sheet_title_input = QLineEdit()
        self.sheet_title_input.setPlaceholderText("Optional Top Header (e.g., Forensic Ballistics — Lab Diagrams)")
        c_col.addWidget(self.sheet_title_input)

        layout_row = QHBoxLayout()
        layout_row.setSpacing(8)
        layout_lbl = QLabel("Grid Layout:")
        self.cols_combo = QComboBox()
        self.cols_combo.addItems(["2 Columns (Best for 2–6 photos)", "1 Column (Full-Width Stacked)"])

        pick_imgs_btn = QPushButton("+ Select Images (Max 6)")
        pick_imgs_btn.setObjectName("SecondaryBtn")
        pick_imgs_btn.clicked.connect(self._on_pick_images)

        clear_imgs_btn = QPushButton("Clear")
        clear_imgs_btn.setObjectName("DangerBtn")
        clear_imgs_btn.clicked.connect(self._on_clear_images)

        layout_row.addWidget(layout_lbl)
        layout_row.addWidget(self.cols_combo, stretch=1)
        layout_row.addWidget(pick_imgs_btn)
        layout_row.addWidget(clear_imgs_btn)
        c_col.addLayout(layout_row)

        self.selected_list = QListWidget()
        self.selected_list.setStyleSheet(
            "background-color: #FAF6F0; border: 1px solid #E5DCCB; border-radius: 8px; padding: 6px;"
        )
        c_col.addWidget(self.selected_list, stretch=1)

        export_btn = QPushButton("Generate & Save A4 Print Sheet (PNG)")
        export_btn.setObjectName("PrimaryBtn")
        export_btn.clicked.connect(self._on_export_a4_collage)
        c_col.addWidget(export_btn)

        columns.addWidget(collage_card, stretch=1)

        # ---------------- RIGHT CARD: LOCAL FILE VAULT ----------------
        vault_card = QFrame()
        vault_card.setObjectName("TaskCard")
        v_col = QVBoxLayout(vault_card)
        v_col.setContentsMargins(18, 18, 18, 18)
        v_col.setSpacing(10)

        v_heading = QLabel("Saved Reference Files & PDFs")
        v_heading.setObjectName("SectionHeading")
        v_col.addWidget(v_heading)

        v_row1 = QHBoxLayout()
        v_row1.setSpacing(8)
        self.file_title_input = QLineEdit()
        self.file_title_input.setPlaceholderText("Title (leave blank to use filename)")

        self.file_subj_combo = QComboBox()
        self.file_subj_combo.setEditable(True)
        self.file_subj_combo.setMinimumWidth(145)
        self.file_subj_combo.lineEdit().setPlaceholderText("Subject tag...")

        v_row1.addWidget(self.file_title_input, stretch=1)
        v_row1.addWidget(self.file_subj_combo)
        v_col.addLayout(v_row1)

        attach_btn = QPushButton("+ Save File / PDF to Local Vault")
        attach_btn.setObjectName("PrimaryBtn")
        attach_btn.clicked.connect(self._on_attach_file)
        v_col.addWidget(attach_btn)

        self.files_scroll = QScrollArea()
        self.files_scroll.setWidgetResizable(True)
        self.files_container = QWidget()
        self.files_list_layout = QVBoxLayout(self.files_container)
        self.files_list_layout.setContentsMargins(0, 6, 0, 0)
        self.files_list_layout.setSpacing(8)
        self.files_scroll.setWidget(self.files_container)
        v_col.addWidget(self.files_scroll, stretch=1)

        columns.addWidget(vault_card, stretch=1)
        root.addLayout(columns, stretch=1)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def refresh(self):
        current_tag = self.file_subj_combo.currentText()
        self.file_subj_combo.blockSignals(True)
        self.file_subj_combo.clear()
        self.file_subj_combo.addItem("General")
        for s in get_subjects():
            self.file_subj_combo.addItem(s["name"])
        self.file_subj_combo.setCurrentText(current_tag or "General")
        self.file_subj_combo.blockSignals(False)

        self._render_files()

    def _render_files(self):
        self._clear_layout(self.files_list_layout)
        files = get_library_files()
        if not files:
            empty = QLabel("No files saved in your vault yet. Attach PDFs, notices, or print sheets above.")
            empty.setObjectName("DateSubLabel")
            empty.setWordWrap(True)
            self.files_list_layout.addWidget(empty)
            self.files_list_layout.addStretch()
            return

        for f in files:
            row_frame = QFrame()
            row_frame.setStyleSheet("background-color: #FAF6F0; border: 1px solid #E5DCCB; border-radius: 8px;")
            row = QHBoxLayout(row_frame)
            row.setContentsMargins(12, 8, 12, 8)
            row.setSpacing(8)

            info = QVBoxLayout()
            info.setSpacing(2)

            top = QHBoxLayout()
            tag_pill = QLabel(f.get("subject_tag") or "General")
            tag_pill.setObjectName("BadgePill")
            t_lbl = QLabel(f["title"])
            t_lbl.setObjectName("TaskTitle")
            top.addWidget(tag_pill)
            top.addWidget(t_lbl)
            top.addStretch()
            info.addLayout(top)

            p_name = Path(f["file_path"]).name
            meta = QLabel(f"Added {f['added_on']}  •  {p_name}")
            meta.setObjectName("TaskMeta")
            info.addWidget(meta)
            row.addLayout(info, stretch=1)

            open_btn = QPushButton("Open")
            open_btn.setObjectName("SecondaryBtn")
            open_btn.clicked.connect(lambda checked=False, fp=f["file_path"]: self._open_file(fp))

            del_btn = QPushButton("Delete")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda checked=False, fid=f["id"]: self._delete_file(fid))

            row.addWidget(open_btn)
            row.addWidget(del_btn)
            self.files_list_layout.addWidget(row_frame)

        self.files_list_layout.addStretch()

    # ---------------- COLLAGE ACTIONS ----------------

    def _on_pick_images(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Lab Diagrams or Photos",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if not paths:
            return
        for p in paths:
            if len(self.selected_images) >= 6:
                break
            if p not in self.selected_images:
                self.selected_images.append(p)
        self._sync_selected_list()

    def _on_clear_images(self):
        self.selected_images.clear()
        self._sync_selected_list()

    def _sync_selected_list(self):
        self.selected_list.clear()
        for idx, p in enumerate(self.selected_images, start=1):
            self.selected_list.addItem(f"{idx}. {Path(p).name}")

    def _on_export_a4_collage(self):
        if not self.selected_images:
            QMessageBox.warning(self, "No Images Selected", "Please select 1 to 6 images first.")
            return

        ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)
        default_out = str(ATTACHMENTS_DIR / "Adment_A4_Print_Sheet.png")
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save 300-DPI A4 Print Sheet", default_out, "PNG Image (*.png)"
        )
        if not save_path:
            return

        # Create crisp white 300-DPI A4 canvas
        canvas = QImage(A4_WIDTH_PX, A4_HEIGHT_PX, QImage.Format_RGB32)
        canvas.fill(QColor("#FFFFFF"))

        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.Antialiasing)

        margin = 140
        top_cursor = margin
        header_text = self.sheet_title_input.text().strip()

        if header_text:
            painter.setPen(QColor("#2C2522"))
            h_font = QFont("Segoe UI", 42, QFont.Bold)
            painter.setFont(h_font)
            painter.drawText(
                QRect(margin, top_cursor, A4_WIDTH_PX - 2 * margin, 90),
                Qt.AlignLeft | Qt.AlignVCenter,
                header_text
            )
            top_cursor += 110
            painter.setPen(QPen(QColor("#B83B3A"), 4))
            painter.drawLine(margin, top_cursor, A4_WIDTH_PX - margin, top_cursor)
            top_cursor += 50

        cols = 1 if self.cols_combo.currentIndex() == 1 or len(self.selected_images) == 1 else 2
        rows = math.ceil(len(self.selected_images) / cols)
        gap = 70
        caption_h = 65

        usable_w = A4_WIDTH_PX - (2 * margin) - (gap * (cols - 1))
        usable_h = A4_HEIGHT_PX - top_cursor - margin - (gap * (rows - 1))
        cell_w = usable_w // cols
        cell_h = usable_h // rows
        img_box_h = max(120, cell_h - caption_h)

        cap_font = QFont("Segoe UI", 26)
        border_pen = QPen(QColor("#D8CCB8"), 3)

        for idx, img_path in enumerate(self.selected_images):
            r = idx // cols
            c = idx % cols
            x = margin + c * (cell_w + gap)
            y = top_cursor + r * (cell_h + gap)

            # Subtle frame around each cell
            painter.setPen(border_pen)
            painter.drawRect(x, y, cell_w, img_box_h)

            img = QImage(img_path)
            if not img.isNull():
                scaled = img.scaled(
                    cell_w - 24, img_box_h - 24,
                    Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                ix = x + (cell_w - scaled.width()) // 2
                iy = y + (img_box_h - scaled.height()) // 2
                painter.drawImage(ix, iy, scaled)

            # Filename caption below image
            painter.setPen(QColor("#4A3F3A"))
            painter.setFont(cap_font)
            caption = f"Fig {idx + 1}: {Path(img_path).stem}"
            painter.drawText(
                QRect(x, y + img_box_h + 8, cell_w, caption_h - 8),
                Qt.AlignCenter,
                caption
            )

        painter.end()
        canvas.save(save_path, "PNG")

        # Also log the generated A4 print sheet into the File Library
        add_library_file(
            title=header_text or Path(save_path).stem,
            subject_tag=self.file_subj_combo.currentText() or "Print Sheet",
            source_file_path=save_path,
        )
        self.refresh()
        QMessageBox.information(
            self, "A4 Print Sheet Ready",
            f"Saved 300-DPI A4 print sheet to:\n{save_path}\n\nIt has also been added to your Saved Reference Files!"
        )

    # ---------------- VAULT ACTIONS ----------------

    def _on_attach_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select File or PDF to Save in Adment Vault", "", "All Files (*.*)"
        )
        if not path:
            return
        add_library_file(
            title=self.file_title_input.text(),
            subject_tag=self.file_subj_combo.currentText(),
            source_file_path=path,
        )
        self.file_title_input.clear()
        self.refresh()

    def _open_file(self, file_path: str):
        p = Path(file_path)
        if not p.exists():
            QMessageBox.warning(self, "File Missing", "That file could not be found on disk.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    def _delete_file(self, file_id: int):
        delete_library_file(file_id)
        self.refresh()