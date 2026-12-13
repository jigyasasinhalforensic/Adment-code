import sys
from PySide6.QtWidgets import QApplication
from database import init_db
from scheduler import rebuild_schedule
from reminders import ReminderEngine
from ui.styles import APP_STYLESHEET
from ui.main_window import MainWindow


def main():
    # 1. Open/create the SQLite database & daily backup
    init_db()

    # 2. Recalculate today's schedule (automatically rolls forward any missed goals)
    rebuild_schedule()

    # 3. Start the desktop engine and apply your Sand Ivory & Terracotta stylesheet
    app = QApplication(sys.argv)
    app.setApplicationName("ADMENT")
    app.setStyleSheet(APP_STYLESHEET)

    # 4. Start the 12:00 PM & 8:00 PM local desktop reminder engine
    reminder_engine = ReminderEngine()

    # 5. Open the full Adment desktop window
    window = MainWindow(reminder_engine=reminder_engine)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()