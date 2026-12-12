APP_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #FAF6F0;
    color: #2C2522;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 14px;
}

/* Sidebar Navigation */
#Sidebar {
    background-color: #F2ECE1;
    border-right: 1px solid #E3D9C8;
}

#BrandTitle {
    color: #B83B3A;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 3px;
}

#BrandSubtitle {
    color: #7D7068;
    font-size: 11px;
    letter-spacing: 1px;
}

#JigyasaMonogram {
    background-color: #B83B3A;
    color: #FAF6F0;
    font-family: "Georgia", serif;
    font-size: 15px;
    font-weight: bold;
    border-radius: 17px;
}

QPushButton#NavBtn {
    background-color: transparent;
    color: #4A3F3A;
    text-align: left;
    padding: 10px 16px;
    border-radius: 8px;
    font-size: 13.5px;
    font-weight: 500;
    border: none;
}

QPushButton#NavBtn:hover {
    background-color: #E9E0D1;
    color: #2C2522;
}

QPushButton#NavBtn[active="true"] {
    background-color: #B83B3A;
    color: #FAF6F0;
    font-weight: 600;
}

/* Headers & Typography */
#GreetingLabel {
    color: #2C2522;
    font-size: 24px;
    font-weight: 600;
}

#DateSubLabel {
    color: #7D7068;
    font-size: 13px;
}

#SectionHeading {
    color: #2C2522;
    font-size: 16px;
    font-weight: 600;
}

/* Primary & Secondary Buttons */
QPushButton#PrimaryBtn {
    background-color: #B83B3A;
    color: #FAF6F0;
    border: none;
    border-radius: 8px;
    padding: 10px 18px;
    font-weight: 600;
    font-size: 13.5px;
}

QPushButton#PrimaryBtn:hover {
    background-color: #9F302F;
}

QPushButton#PrimaryBtn:pressed {
    background-color: #872726;
}

QPushButton#SecondaryBtn {
    background-color: #F2ECE1;
    color: #2C2522;
    border: 1px solid #D8CCB8;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 500;
}

QPushButton#SecondaryBtn:hover {
    background-color: #E8DFD0;
}

QPushButton#DangerBtn {
    background-color: transparent;
    color: #B83B3A;
    border: 1px solid #D9B3B2;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12.5px;
}

QPushButton#DangerBtn:hover {
    background-color: #F6E6E5;
}

/* Cards */
#TaskCard {
    background-color: #FFFDF9;
    border: 1px solid #E5DCCB;
    border-radius: 12px;
}

#TaskCard[completed="true"] {
    background-color: #F5F0E6;
    border: 1px solid #E2D9C8;
}

#TaskTitle {
    color: #2C2522;
    font-size: 15px;
    font-weight: 600;
}

#TaskMeta {
    color: #7D7068;
    font-size: 12.5px;
}

#BadgePill {
    background-color: #F5E6E5;
    color: #B83B3A;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 11.5px;
    font-weight: 600;
}

#StepperBtn {
    background-color: #F2ECE1;
    color: #2C2522;
    border: 1px solid #D8CCB8;
    border-radius: 6px;
    font-weight: bold;
    font-size: 14px;
    min-width: 28px;
    max-width: 28px;
    min-height: 28px;
    max-height: 28px;
}

#StepperBtn:hover {
    background-color: #B83B3A;
    color: #FAF6F0;
    border-color: #B83B3A;
}

/* Bottom Command Bar & Expandable Chat Drawer */
#CommandBarContainer {
    background-color: #FFFDF9;
    border: 1px solid #DFD4C2;
    border-radius: 12px;
}

#ChatDrawer {
    background-color: #FFFDF9;
    border: 1px solid #DFD4C2;
    border-bottom: none;
    border-top-left-radius: 12px;
    border-top-right-radius: 12px;
}

QLineEdit, QTextEdit, QComboBox, QSpinBox, QDateEdit {
    background-color: #FFFDF9;
    color: #2C2522;
    border: 1px solid #D8CCB8;
    border-radius: 8px;
    padding: 7px 10px;
    font-size: 13.5px;
}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus {
    border: 1.5px solid #B83B3A;
}

QScrollArea {
    border: none;
    background-color: transparent;
}
"""