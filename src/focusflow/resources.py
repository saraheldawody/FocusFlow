from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


PACKAGE_ROOT = Path(__file__).resolve().parent
ASSETS_DIR = PACKAGE_ROOT / "assets"
APP_ICON_PATH = ASSETS_DIR / "logo.svg"
APP_ICON_NAME = "focusflow"


def load_app_icon() -> QIcon:
    themed_icon = QIcon.fromTheme(APP_ICON_NAME)
    if not themed_icon.isNull():
        return themed_icon
    return _draw_app_icon()


def _draw_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 22, 24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        outer_rect = QRectF(0, 0, size, size)
        painter.setBrush(QColor("#F5F1E8"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(outer_rect, size * 0.22, size * 0.22)

        inner_rect = QRectF(size * 0.08, size * 0.08, size * 0.84, size * 0.84)
        painter.setBrush(QColor("#0F6C7A"))
        painter.drawRoundedRect(inner_rect, size * 0.18, size * 0.18)

        ring_pen = QPen(QColor("#FFF8EC"))
        ring_pen.setWidthF(max(1.5, size * 0.045))
        painter.setPen(ring_pen)
        painter.setBrush(QBrush(QColor("#2C9C86")))
        painter.drawEllipse(QRectF(size * 0.24, size * 0.24, size * 0.52, size * 0.52))

        painter.setBrush(QBrush(QColor("#FFF8EC")))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(size * 0.35, size * 0.35, size * 0.30, size * 0.30))

        hand_pen = QPen(QColor("#D07A43"))
        hand_pen.setWidthF(max(1.5, size * 0.04))
        hand_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(hand_pen)
        center = QPointF(size * 0.50, size * 0.50)
        painter.drawLine(center, QPointF(size * 0.50, size * 0.39))
        painter.drawLine(center, QPointF(size * 0.60, size * 0.56))

        leaf_path = QPainterPath()
        leaf_path.moveTo(size * 0.50, size * 0.23)
        leaf_path.cubicTo(size * 0.40, size * 0.30, size * 0.40, size * 0.40, size * 0.50, size * 0.46)
        leaf_path.cubicTo(size * 0.60, size * 0.40, size * 0.60, size * 0.30, size * 0.50, size * 0.23)
        painter.setBrush(QBrush(QColor("#5DC0B1")))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(leaf_path)

        painter.end()
        icon.addPixmap(pixmap)
    return icon
