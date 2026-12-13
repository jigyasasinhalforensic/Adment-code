from datetime import datetime
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QPixmap, QPainter, QColor, QIcon
from PySide6.QtWidgets import QSystemTrayIcon, QApplication
from database import get_local_today, get_today_tasks, get_setting, set_setting


def _build_terracotta_tray_icon() -> QIcon:
    """Draws a clean Muted Terracotta 'A' badge icon for the Windows notification tray."""
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor("#B83B3A"))
    painter.setPen(QColor("#B83B3A"))
    painter.drawRoundedRect(4, 4, 56, 56, 16, 16)

    painter.setPen(QColor("#FAF6F0"))
    font = painter.font()
    font.setPointSize(28)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pix.rect(), 0x0084, "A")  # Centered 'A'
    painter.end()
    return QIcon(pix)


class ReminderEngine(QObject):
    """Watches local system time and sends gentle 12:00 PM & 8:00 PM Windows notifications."""

    reminder_triggered = Signal(str, str)  # (title, message) so UI can also show a banner

    def __init__(self, parent=None):
        super().__init__(parent)

        # Set up Windows system tray icon so native Windows notifications work cleanly
        self.tray = QSystemTrayIcon(_build_terracotta_tray_icon(), self)
        self.tray.setToolTip("ADMENT — Academic Work & Scheduling Assistant")
        self.tray.show()

        # Check the local clock every 30 seconds
        self.timer = QTimer(self)
        self.timer.setInterval(30_000)
        self.timer.timeout.connect(self.check_now)
        self.timer.start()

    def _pending_summary(self) -> tuple[int, str]:
        """Returns (count_of_pending_tasks, readable_summary_text) for today."""
        tasks = get_today_tasks()
        pending = [t for t in tasks if not t["is_completed"]]
        if not pending:
            return 0, ""

        lines = []
        for t in pending[:4]:
            rem = max(0, t["planned_units"] - t["daily_completed"])
            lines.append(f"• {t['title']}: {rem} {t['unit_label']} left")
        if len(pending) > 4:
            lines.append(f"...and {len(pending) - 4} more item(s).")
        return len(pending), "\n".join(lines)

    def send_notification(self, title: str, message: str) -> None:
        """Displays a native Windows desktop notification and emits a gentle UI signal."""
        QApplication.beep()
        if QSystemTrayIcon.supportsMessages():
            self.tray.showMessage(title, message, QSystemTrayIcon.Information, 9000)
        self.reminder_triggered.emit(title, message)

    def send_test_reminder(self) -> None:
        """Triggered when you click 'Test Reminder Now' in Settings."""
        count, summary = self._pending_summary()
        if count == 0:
            self.send_notification(
                "ADMENT Reminder Preview",
                "All compulsory work for today is already complete, Jayy! Your bunny is happy."
            )
        else:
            self.send_notification(
                f"ADMENT Check-In ({count} task{'s' if count > 1 else ''} remaining today)",
                summary
            )

    def check_now(self) -> None:
        """Checks whether it is time for the morning (12:00) or evening (20:00) reminder."""
        if get_setting("reminders_enabled", "1") != "1":
            return

        now = datetime.now()
        current_hhmm = now.strftime("%H:%M")
        today_str = get_local_today().strftime("%Y-%m-%d")

        morning_time = get_setting("morning_reminder", "12:00")
        evening_time = get_setting("evening_reminder", "20:00")

        # 1. Midday / Morning Check-In (default 12:00 PM)
        if current_hhmm == morning_time and get_setting("last_morning_sent") != today_str:
            set_setting("last_morning_sent", today_str)
            count, summary = self._pending_summary()
            if count > 0:
                self.send_notification(
                    f"Midday Check-In, Jayy — {count} compulsory task{'s' if count > 1 else ''} today",
                    summary
                )

        # 2. Evening Wrap-Up Check-In (default 8:00 PM / 20:00)
        if current_hhmm == evening_time and get_setting("last_evening_sent") != today_str:
            set_setting("last_evening_sent", today_str)
            count, summary = self._pending_summary()
            if count > 0:
                self.send_notification(
                    f"Evening Wrap-Up, Jayy — {count} task{'s' if count > 1 else ''} left before rest",
                    summary
                )