from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QLineEdit, QSpinBox, QComboBox, QFrame, QScrollArea,
    QCheckBox, QMessageBox
)
from database import (
    upsert_stationery_item, get_stationery_items, update_stationery_qty,
    delete_stationery_item, add_shopping_item, get_shopping_items,
    toggle_shopping_item, delete_shopping_item
)


class StationeryPage(QWidget):
    """Stationery Inventory & Smart To-Buy Shopping List."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 30, 36, 24)
        root.setSpacing(16)

        # Page Header
        title = QLabel("To Buy & Stationery Inventory")
        title.setObjectName("GreetingLabel")
        sub = QLabel(
            "Track your sheets, pens, and lab files at home—and automatically push low-stock supplies to your To-Buy list."
        )
        sub.setObjectName("DateSubLabel")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        columns = QHBoxLayout()
        columns.setSpacing(18)

        # ---------------- LEFT COLUMN: STATIONERY INVENTORY ----------------
        inv_card = QFrame()
        inv_card.setObjectName("TaskCard")
        inv_col = QVBoxLayout(inv_card)
        inv_col.setContentsMargins(18, 18, 18, 18)
        inv_col.setSpacing(10)

        inv_heading = QLabel("Desk & Lab Stationery Stock")
        inv_heading.setObjectName("SectionHeading")
        inv_col.addWidget(inv_heading)

        self.inv_name_input = QLineEdit()
        self.inv_name_input.setPlaceholderText("Item (e.g., A4 Ruled Sheets, Practical File)")

        qty_row = QHBoxLayout()
        qty_row.setSpacing(8)

        self.inv_qty_spin = QSpinBox()
        self.inv_qty_spin.setRange(0, 1000)
        self.inv_qty_spin.setValue(10)
        self.inv_qty_spin.setPrefix("Qty: ")

        self.inv_unit_input = QLineEdit("pcs")
        self.inv_unit_input.setMaximumWidth(80)
        self.inv_unit_input.setPlaceholderText("Unit")

        self.inv_low_spin = QSpinBox()
        self.inv_low_spin.setRange(0, 500)
        self.inv_low_spin.setValue(3)
        self.inv_low_spin.setPrefix("Alert ≤ ")

        qty_row.addWidget(self.inv_qty_spin)
        qty_row.addWidget(self.inv_unit_input)
        qty_row.addWidget(self.inv_low_spin)

        add_inv_btn = QPushButton("+ Save Stationery Item")
        add_inv_btn.setObjectName("PrimaryBtn")
        add_inv_btn.clicked.connect(self._on_add_inventory)

        inv_col.addWidget(self.inv_name_input)
        inv_col.addLayout(qty_row)
        inv_col.addWidget(add_inv_btn)

        self.inv_scroll = QScrollArea()
        self.inv_scroll.setWidgetResizable(True)
        self.inv_container = QWidget()
        self.inv_list_layout = QVBoxLayout(self.inv_container)
        self.inv_list_layout.setContentsMargins(0, 6, 0, 0)
        self.inv_list_layout.setSpacing(8)
        self.inv_scroll.setWidget(self.inv_container)
        inv_col.addWidget(self.inv_scroll, stretch=1)

        push_low_btn = QPushButton("Send Low-Stock Items to To Buy →")
        push_low_btn.setObjectName("SecondaryBtn")
        push_low_btn.clicked.connect(self._on_push_low_stock)
        inv_col.addWidget(push_low_btn)

        columns.addWidget(inv_card, stretch=1)

        # ---------------- RIGHT COLUMN: TO BUY SHOPPING LIST ----------------
        shop_card = QFrame()
        shop_card.setObjectName("TaskCard")
        shop_col = QVBoxLayout(shop_card)
        shop_col.setContentsMargins(18, 18, 18, 18)
        shop_col.setSpacing(10)

        shop_heading = QLabel("To-Buy Checklist")
        shop_heading.setObjectName("SectionHeading")
        shop_col.addWidget(shop_heading)

        shop_row1 = QHBoxLayout()
        shop_row1.setSpacing(8)

        self.shop_name_input = QLineEdit()
        self.shop_name_input.setPlaceholderText("What do you need to buy or print?")
        self.shop_name_input.returnPressed.connect(self._on_add_shopping)

        self.shop_qty_input = QLineEdit()
        self.shop_qty_input.setPlaceholderText("Qty (e.g., 1 pack)")
        self.shop_qty_input.setMaximumWidth(115)

        shop_row1.addWidget(self.shop_name_input, stretch=1)
        shop_row1.addWidget(self.shop_qty_input)

        shop_row2 = QHBoxLayout()
        shop_row2.setSpacing(8)

        self.shop_cat_combo = QComboBox()
        self.shop_cat_combo.addItems(["Stationery", "Print / Photocopy", "Lab Supply", "College Essential", "Personal"])

        add_shop_btn = QPushButton("+ Add to List")
        add_shop_btn.setObjectName("PrimaryBtn")
        add_shop_btn.clicked.connect(self._on_add_shopping)

        shop_row2.addWidget(self.shop_cat_combo, stretch=1)
        shop_row2.addWidget(add_shop_btn)

        shop_col.addLayout(shop_row1)
        shop_col.addLayout(shop_row2)

        self.shop_scroll = QScrollArea()
        self.shop_scroll.setWidgetResizable(True)
        self.shop_container = QWidget()
        self.shop_list_layout = QVBoxLayout(self.shop_container)
        self.shop_list_layout.setContentsMargins(0, 6, 0, 0)
        self.shop_list_layout.setSpacing(8)
        self.shop_scroll.setWidget(self.shop_container)
        shop_col.addWidget(self.shop_scroll, stretch=1)

        columns.addWidget(shop_card, stretch=1)
        root.addLayout(columns, stretch=1)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def refresh(self):
        self._render_inventory()
        self._render_shopping()

    def _render_inventory(self):
        self._clear_layout(self.inv_list_layout)
        items = get_stationery_items()
        if not items:
            empty = QLabel("No stationery tracked yet. Add your sheets, pens, or files above.")
            empty.setObjectName("DateSubLabel")
            empty.setWordWrap(True)
            self.inv_list_layout.addWidget(empty)
            self.inv_list_layout.addStretch()
            return

        for it in items:
            row_frame = QFrame()
            row_frame.setStyleSheet("background-color: #FAF6F0; border: 1px solid #E5DCCB; border-radius: 8px;")
            row = QHBoxLayout(row_frame)
            row.setContentsMargins(12, 8, 12, 8)
            row.setSpacing(8)

            name_lbl = QLabel(it["item_name"])
            name_lbl.setObjectName("TaskTitle")
            row.addWidget(name_lbl, stretch=1)

            if it["quantity"] <= it["low_threshold"]:
                low_pill = QLabel("Low Stock")
                low_pill.setObjectName("BadgePill")
                row.addWidget(low_pill)

            minus_btn = QPushButton("−")
            minus_btn.setObjectName("StepperBtn")
            minus_btn.clicked.connect(
                lambda checked=False, iid=it["id"], q=it["quantity"]: self._change_qty(iid, q - 1)
            )

            qty_lbl = QLabel(f"{it['quantity']} {it['unit']}")
            qty_lbl.setStyleSheet("font-weight: 600; min-width: 64px;")
            qty_lbl.setAlignment(Qt.AlignCenter)

            plus_btn = QPushButton("+")
            plus_btn.setObjectName("StepperBtn")
            plus_btn.clicked.connect(
                lambda checked=False, iid=it["id"], q=it["quantity"]: self._change_qty(iid, q + 1)
            )

            del_btn = QPushButton("×")
            del_btn.setObjectName("DangerBtn")
            del_btn.setFixedWidth(28)
            del_btn.clicked.connect(lambda checked=False, iid=it["id"]: self._delete_inv(iid))

            row.addWidget(minus_btn)
            row.addWidget(qty_lbl)
            row.addWidget(plus_btn)
            row.addWidget(del_btn)
            self.inv_list_layout.addWidget(row_frame)

        self.inv_list_layout.addStretch()

    def _render_shopping(self):
        self._clear_layout(self.shop_list_layout)
        items = get_shopping_items()
        if not items:
            empty = QLabel("Nothing on your To-Buy list right now.")
            empty.setObjectName("DateSubLabel")
            self.shop_list_layout.addWidget(empty)
            self.shop_list_layout.addStretch()
            return

        for s in items:
            row_frame = QFrame()
            row_frame.setStyleSheet("background-color: #FAF6F0; border: 1px solid #E5DCCB; border-radius: 8px;")
            row = QHBoxLayout(row_frame)
            row.setContentsMargins(12, 8, 12, 8)
            row.setSpacing(8)

            chk = QCheckBox()
            chk.setChecked(bool(s["is_bought"]))
            chk.stateChanged.connect(
                lambda state, sid=s["id"]: self._toggle_shop(sid, state == Qt.Checked.value)
            )

            cat_pill = QLabel(s["category"])
            cat_pill.setObjectName("BadgePill")

            lbl = QLabel(f"{s['item_name']}  ({s['quantity_needed']})")
            if s["is_bought"]:
                lbl.setStyleSheet("color: #8E827A; text-decoration: line-through;")

            del_btn = QPushButton("Remove")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda checked=False, sid=s["id"]: self._delete_shop(sid))

            row.addWidget(chk)
            row.addWidget(cat_pill)
            row.addWidget(lbl, stretch=1)
            row.addWidget(del_btn)
            self.shop_list_layout.addWidget(row_frame)

        self.shop_list_layout.addStretch()

    def _on_add_inventory(self):
        name = self.inv_name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Item", "Please enter a stationery item name.")
            return
        upsert_stationery_item(
            item_name=name,
            quantity=self.inv_qty_spin.value(),
            unit=self.inv_unit_input.text().strip() or "pcs",
            low_threshold=self.inv_low_spin.value(),
        )
        self.inv_name_input.clear()
        self.refresh()

    def _change_qty(self, item_id: int, new_qty: int):
        update_stationery_qty(item_id, new_qty)
        self.refresh()

    def _delete_inv(self, item_id: int):
        delete_stationery_item(item_id)
        self.refresh()

    def _on_push_low_stock(self):
        inv = get_stationery_items()
        low_items = [it for it in inv if it["quantity"] <= it["low_threshold"]]
        if not low_items:
            QMessageBox.information(self, "Stock Looks Good", "None of your stationery items are low right now!")
            return

        existing_names = {s["item_name"].lower() for s in get_shopping_items() if not s["is_bought"]}
        added = 0
        for it in low_items:
            if it["item_name"].lower() not in existing_names:
                add_shopping_item(it["item_name"], f"Restock ({it['unit']})", "Stationery")
                added += 1

        self.refresh()
        QMessageBox.information(
            self, "To-Buy List Updated",
            f"Added {added} low-stock item(s) to your To-Buy checklist."
        )

    def _on_add_shopping(self):
        name = self.shop_name_input.text().strip()
        if not name:
            return
        add_shopping_item(
            item_name=name,
            quantity_needed=self.shop_qty_input.text().strip() or "1",
            category=self.shop_cat_combo.currentText(),
        )
        self.shop_name_input.clear()
        self.shop_qty_input.clear()
        self.refresh()

    def _toggle_shop(self, item_id: int, is_bought: bool):
        toggle_shopping_item(item_id, is_bought)
        self.refresh()

    def _delete_shop(self, item_id: int):
        delete_shopping_item(item_id)
        self.refresh()