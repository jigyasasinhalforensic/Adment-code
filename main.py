import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QLabel
from PySide6.QtCore import Qt

def main():
    # 1. Start the desktop app engine
    app = QApplication(sys.argv)

    # 2. Create the main window frame
    window = QMainWindow()
    window.setWindowTitle("ADMENT — Academic Work & Scheduling Assistant")
    window.resize(950, 620)
    window.setStyleSheet("background-color: #FAF6F0;")

    # 3. Place a temporary welcome note in the center
    welcome = QLabel("Welcome to ADMENT, Jayy.")
    welcome.setAlignment(Qt.AlignCenter)
    welcome.setStyleSheet("color: #B83B3A; font-size: 22px; font-weight: bold;")
    window.setCentralWidget(welcome)

    # 4. Show the window and keep it open until you close it
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()