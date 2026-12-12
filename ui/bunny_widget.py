from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QPen, QColor, QPainterPath
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class BunnyCanvas(QWidget):
    """Minimalist terracotta line-art bunny holding a carrot."""

    def __init__(self, celebration: bool = False, parent=None):
        super().__init__(parent)
        self.celebration = celebration
        self.setFixedSize(180, 165)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        terracotta = QColor("#B83B3A")
        warm_leaf = QColor("#5C7A54")
        soft_fill = QColor("#F7ECEA")

        pen = QPen(terracotta, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)

        # Celebration sparkles when an entire assignment is finished
        if self.celebration:
            spark_pen = QPen(terracotta, 1.6, Qt.SolidLine, Qt.RoundCap)
            painter.setPen(spark_pen)
            sparkles = [(32, 34), (148, 30), (24, 92), (156, 88)]
            for sx, sy in sparkles:
                painter.drawLine(sx - 5, sy, sx + 5, sy)
                painter.drawLine(sx, sy - 5, sx, sy + 5)
            painter.setPen(pen)

        # Left Ear
        left_ear = QPainterPath()
        left_ear.moveTo(76, 56)
        left_ear.cubicTo(64, 22, 74, 14, 83, 52)
        painter.drawPath(left_ear)

        # Right Ear
        right_ear = QPainterPath()
        right_ear.moveTo(96, 52)
        right_ear.cubicTo(106, 15, 118, 22, 104, 57)
        painter.drawPath(right_ear)

        # Head
        painter.setBrush(soft_fill)
        painter.drawEllipse(QRectF(66, 50, 48, 42))

        # Happy curved eyes
        eye_left = QPainterPath()
        eye_left.moveTo(78, 69)
        eye_left.quadTo(82, 64, 86, 69)
        painter.drawPath(eye_left)

        eye_right = QPainterPath()
        eye_right.moveTo(94, 69)
        eye_right.quadTo(98, 64, 102, 69)
        painter.drawPath(eye_right)

        # Tiny nose & smile
        painter.drawPoint(QPointF(90, 75))
        smile = QPainterPath()
        smile.moveTo(86, 79)
        smile.quadTo(90, 83, 94, 79)
        painter.drawPath(smile)

        # Body
        body = QPainterPath()
        body.moveTo(68, 90)
        body.cubicTo(54, 112, 58, 142, 76, 144)
        body.lineTo(104, 144)
        body.cubicTo(122, 142, 126, 112, 112, 90)
        painter.drawPath(body)

        # Carrot held in paws
        carrot = QPainterPath()
        carrot.moveTo(76, 108)
        carrot.lineTo(108, 118)
        carrot.lineTo(79, 126)
        carrot.closeSubpath()
        painter.setBrush(QColor("#F3D7D5"))
        painter.drawPath(carrot)

        # Carrot leaves
        leaf_pen = QPen(warm_leaf, 2.0, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(leaf_pen)
        painter.drawLine(108, 118, 118, 111)
        painter.drawLine(108, 118, 120, 118)
        painter.drawLine(108, 118, 117, 125)

        # Little paws holding the carrot
        painter.setPen(pen)
        painter.setBrush(soft_fill)
        painter.drawEllipse(QRectF(72, 106, 12, 10))
        painter.drawEllipse(QRectF(94, 112, 12, 10))


class BunnyRewardWidget(QWidget):
    """Displayed ONLY when today's compulsory work list is completely finished."""

    def __init__(self, full_celebration: bool = False, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(6)

        self.canvas = BunnyCanvas(celebration=full_celebration)
        layout.addWidget(self.canvas, alignment=Qt.AlignCenter)

        title = QLabel("All compulsory work for today is complete, Jayy.")
        title.setStyleSheet("color: #B83B3A; font-size: 15px; font-weight: 600;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        sub = QLabel(
            "A well-earned carrot. You can rest easy or get ahead whenever you're ready."
            if not full_celebration
            else "Milestone cleared! Your academic record has been updated."
        )
        sub.setStyleSheet("color: #7D7068; font-size: 13px;")
        sub.setAlignment(Qt.AlignCenter)
        layout.addWidget(sub)