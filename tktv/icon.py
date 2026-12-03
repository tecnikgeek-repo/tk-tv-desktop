"""Icona di tk-tv disegnata via codice: la stessa «LiveTv» dell'app Android (TV con antenna e play)."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap


def live_tv_path(x, y, unit):
    """Tracciato del simbolo LiveTv (griglia Material 24x24) con origine (x, y) e lato unità `unit`."""
    def pt(px, py):
        return QPointF(x + px * unit, y + py * unit)

    body = QPainterPath()
    body.setFillRule(Qt.FillRule.OddEvenFill)
    body.addRoundedRect(QRectF(pt(1, 6), pt(23, 22)), 2 * unit, 2 * unit)
    body.addRect(QRectF(pt(3, 8), pt(21, 20)))
    play = QPainterPath()
    play.moveTo(pt(9, 10))
    play.lineTo(pt(9, 18))
    play.lineTo(pt(16, 14))
    play.closeSubpath()
    return body, play


def paint_live_tv(p, rect, color):
    unit = min(rect.width(), rect.height()) / 24.0
    x = rect.x() + (rect.width() - 24 * unit) / 2
    y = rect.y() + (rect.height() - 24 * unit) / 2
    body, play = live_tv_path(x, y, unit)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawPath(body)
    p.drawPath(play)
    pen = QPen(QColor(color), 1.1 * unit, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(x + 12 * unit, y + 6 * unit), QPointF(x + 8 * unit, y + 2.2 * unit))
    p.drawLine(QPointF(x + 12 * unit, y + 6 * unit), QPointF(x + 16 * unit, y + 2.2 * unit))


def render_icon(size):
    """L'icona del programma (QImage)."""
    from tktv.icona_app import immagine
    return immagine(size)


def app_icon():
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(render_icon(size)))
    return icon


def badge_pixmap(size, radius=12):
    """L'icona del programma per testate e finestre."""
    from tktv.icona_app import immagine
    img = immagine(size * 2)
    img.setDevicePixelRatio(2)
    return QPixmap.fromImage(img)
