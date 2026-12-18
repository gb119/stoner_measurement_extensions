"""Launcher icon for the DAQ magnet controller."""

from qtpy.QtCore import QRectF, Qt
from qtpy.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from stoner_measurement.ui.theme import colour


def make_daq_magnet_icon(size: int = 32) -> QIcon:
    """Draw a horseshoe magnet, DAQ card and waveform at the requested size."""
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 32, size / 32)
    outline = QPen(QColor("#30363f"), 1.35)
    outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    # Tilt the magnet so its pole faces point towards the lower left.
    painter.save()
    painter.translate(13.2, 12.0)
    painter.rotate(38)
    magnet = QPainterPath()
    magnet.moveTo(-10.0, 6.0)
    magnet.lineTo(-10.0, -1.0)
    magnet.cubicTo(-10.0, -13.0, 10.0, -13.0, 10.0, -1.0)
    magnet.lineTo(10.0, 6.0)
    magnet.lineTo(4.2, 6.0)
    magnet.lineTo(4.2, -1.0)
    magnet.cubicTo(4.2, -6.0, -4.2, -6.0, -4.2, -1.0)
    magnet.lineTo(-4.2, 6.0)
    magnet.closeSubpath()
    painter.fillPath(magnet, QColor("#e64546"))
    painter.save()
    painter.setClipPath(magnet)
    painter.fillRect(QRectF(-10.0, 2.2, 20.0, 3.8), QColor("#d8e1e8"))
    painter.restore()
    painter.strokePath(magnet, outline)
    painter.restore()

    # The green board carries a chip, edge contacts and a silver bracket.
    painter.save()
    painter.translate(23.8, 24.6)
    painter.rotate(-12)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.fillRect(QRectF(-4.2, 2.1, 7.6, 3.0), QColor("#e6b75f"))
    painter.setPen(outline)
    painter.setBrush(QColor("#368d63"))
    painter.drawRoundedRect(QRectF(-6.5, -4.0, 12.6, 7.1), 0.8, 0.8)
    painter.fillRect(QRectF(-3.8, -2.2, 4.4, 3.8), outline.color())
    painter.fillRect(QRectF(2.0, -1.4, 2.6, 1.7), QColor("#b3e4c4"))
    painter.fillRect(QRectF(5.0, -5.0, 1.8, 9.3), QColor("#d8e1e8"))
    painter.restore()

    wave = QPainterPath()
    wave.moveTo(2.3, 26.4)
    wave.cubicTo(4.1, 26.4, 4.7, 22.5, 6.0, 22.5)
    wave.cubicTo(8.0, 22.5, 8.5, 29.6, 10.4, 29.6)
    wave.cubicTo(11.8, 29.6, 12.7, 25.6, 14.8, 25.6)
    wave_pen = QPen(QColor(colour("trace_blue")), 1.8)
    wave_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.strokePath(wave, wave_pen)

    painter.end()
    return QIcon(QPixmap.fromImage(image))
