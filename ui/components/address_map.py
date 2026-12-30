"""Carte d'occupation du bloc principal : barre segmentée proportionnelle.

Chaque sous-réseau est dessiné à sa position réelle dans le réseau
principal, avec sa couleur de service ; l'espace libre reste sombre.
Un survol affiche le détail du segment (nom, CIDR, plage).
"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QToolTip, QWidget

from models.plan import AddressPlan
from ui.components.cards import service_color

_FREE_COLOR = "#1C2F4D"
_BORDER = "#2A4A73"
_LABEL_COLOR = "#8FA6C3"


class AddressMapWidget(QWidget):
    """Visualise l'occupation du réseau principal d'un plan."""

    BAR_HEIGHT = 30

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._plan: AddressPlan | None = None
        self.setMinimumHeight(self.BAR_HEIGHT + 24)
        self.setMouseTracking(True)

    def set_plan(self, plan: AddressPlan | None) -> None:
        self._plan = plan
        self.update()

    def _segments(self) -> list[tuple[float, float, str | None, str]]:
        """(fraction début, fraction taille, couleur ou None, infobulle)."""
        if self._plan is None:
            return []
        total = self._plan.parent.num_addresses
        base = int(self._plan.parent.network_address)
        segments: list[tuple[float, float, str | None, str]] = []
        for index, planned in enumerate(self._plan.subnets):
            net = planned.subnet.network
            tip = (
                f"{planned.subnet.name}\n{net} · "
                f"{planned.details.first_usable} – {planned.details.last_usable}"
            )
            segments.append(
                (
                    (int(net.network_address) - base) / total,
                    net.num_addresses / total,
                    service_color(index),
                    tip,
                )
            )
        for block in self._plan.free_blocks:
            segments.append(
                (
                    (int(block.network_address) - base) / total,
                    block.num_addresses / total,
                    None,
                    f"Espace libre\n{block}",
                )
            )
        segments.sort(key=lambda s: s[0])
        return segments

    def _bar_rect(self) -> QRectF:
        margin = 2
        return QRectF(
            margin, 4, max(10, self.width() - 2 * margin), self.BAR_HEIGHT
        )

    def paintEvent(self, event) -> None:  # noqa: N802 (API Qt)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._plan is None:
            painter.setPen(QColor(_LABEL_COLOR))
            font = QFont(painter.font())
            font.setPixelSize(13)
            painter.setFont(font)
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Aucun plan à afficher pour le moment.",
            )
            painter.end()
            return

        rect = self._bar_rect()
        clip = QPainterPath()
        clip.addRoundedRect(rect, 8, 8)
        painter.setClipPath(clip)
        for start, size, color, _tip in self._segments():
            x = rect.x() + rect.width() * start
            w = max(1.5, rect.width() * size)
            painter.fillRect(QRectF(x, rect.y(), w, rect.height()), QColor(color or _FREE_COLOR))
        painter.setClipping(False)

        border = QPainterPath()
        border.addRoundedRect(rect, 8, 8)
        painter.setPen(QPen(QColor(_BORDER), 1.2))
        painter.strokePath(border, painter.pen())

        painter.setPen(QColor(_LABEL_COLOR))
        font = QFont(painter.font())
        font.setPixelSize(11.5)
        painter.setFont(font)
        y = rect.bottom() + 16
        painter.drawText(int(rect.x()), int(y), str(self._plan.parent.network_address))
        right_text = str(self._plan.parent.broadcast_address)
        painter.drawText(
            int(rect.right() - painter.fontMetrics().horizontalAdvance(right_text)),
            int(y),
            right_text,
        )
        painter.end()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 (API Qt)
        super().mouseMoveEvent(event)
        if self._plan is None:
            QToolTip.hideText()
            return
        rect = self._bar_rect()
        if not rect.contains(event.position()):
            QToolTip.hideText()
            return
        fraction = (event.position().x() - rect.x()) / rect.width()
        for start, size, _color, tip in self._segments():
            if start <= fraction < start + size:
                QToolTip.showText(event.globalPosition().toPoint(), tip, self)
                return
        QToolTip.hideText()
