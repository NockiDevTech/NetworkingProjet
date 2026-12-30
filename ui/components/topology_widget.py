"""Diagramme « topologie suggérée » dessiné en QPainter.

Le routeur (en haut, au centre) relie par un bus horizontal les boîtes
des sous-réseaux, chacune bordée de la couleur du service et surmontée
d'un petit écran. Aucun calcul réseau ici : le widget ne fait qu'afficher
les informations déjà calculées par ``core``.
"""

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from ui import icons

PER_ROW = 4
BOX_HEIGHT = 88
ROW_GAP = 32
TOP_AREA = 72  # place pour le routeur et le bus


@dataclass(frozen=True)
class TopologyItem:
    """Un sous-réseau à dessiner dans le diagramme."""

    name: str
    network: str
    hosts_label: str
    color: str


class TopologyWidget(QWidget):
    """Schéma routeur → sous-réseaux, mis à jour via ``set_subnets``."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = "dark"
        self._items: tuple[TopologyItem, ...] = ()
        self.setMinimumHeight(TOP_AREA + BOX_HEIGHT)

    def set_theme(self, theme: str) -> None:
        """Textes du schéma en clair (thème sombre) ou sombre (thème clair)."""
        self._theme = theme
        self.update()

    def set_subnets(self, items: list[TopologyItem] | tuple[TopologyItem, ...]) -> None:
        self._items = tuple(items)
        rows = max(1, -(-len(self._items) // PER_ROW))
        self.setMinimumHeight(TOP_AREA + rows * (BOX_HEIGHT + ROW_GAP))
        self.update()

    # -- géométrie ------------------------------------------------------
    def _boxes(self) -> list[QRectF]:
        if not self._items:
            return []
        width, height = self.width(), self.height()
        rows = -(-len(self._items) // PER_ROW)
        margin = 14
        gap = 16
        boxes: list[QRectF] = []
        for row in range(rows):
            line = self._items[row * PER_ROW : (row + 1) * PER_ROW]
            count = len(line)
            box_w = (width - 2 * margin - (count - 1) * gap) / count
            top = TOP_AREA + row * (BOX_HEIGHT + ROW_GAP)
            for col in range(count):
                x = margin + col * (box_w + gap)
                boxes.append(QRectF(x, top, box_w, BOX_HEIGHT))
        return boxes

    # -- dessin ---------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802 (API Qt)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self._items:
            painter.setPen(QColor("#7288A5"))
            font = QFont(painter.font())
            font.setPixelSize(14)
            painter.setFont(font)
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Aucun sous-réseau à afficher pour le moment.",
            )
            painter.end()
            return

        boxes = self._boxes()
        center_x = self.width() / 2
        router_bottom = 44
        bus_color = QColor("#3E9BE0")

        # Liaisons : épine verticale, bus par rangée, descentes.
        painter.setPen(QPen(bus_color, 2))
        first_row_top = boxes[0].top()
        painter.drawLine(
            QPointF(center_x, router_bottom), QPointF(center_x, first_row_top - 16)
        )
        for start in range(0, len(boxes), PER_ROW):
            row_boxes = boxes[start : start + PER_ROW]
            bus_y = row_boxes[0].top() - 16
            if len(row_boxes) > 1:
                painter.drawLine(
                    QPointF(row_boxes[0].center().x(), bus_y),
                    QPointF(row_boxes[-1].center().x(), bus_y),
                )
            for box in row_boxes:
                painter.drawLine(QPointF(box.center().x(), bus_y), QPointF(box.center().x(), box.top() + 4))

        for item, box in zip(self._items, boxes):
            self._draw_box(painter, item, box)

        self._draw_router(painter, center_x)
        painter.end()

    def _draw_router(self, painter: QPainter, center_x: float) -> None:
        rect = QRectF(center_x - 31, 8, 62, 36)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        painter.fillPath(path, QColor("#1463C8"))
        painter.setPen(QPen(QColor("#4AA8F7"), 1.6))
        painter.strokePath(path, painter.pen())

        # Double flèche horizontale (symbole routeur).
        pen = QPen(QColor("#FFFFFF"), 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        y = rect.center().y()
        painter.drawLine(QPointF(center_x - 16, y), QPointF(center_x + 16, y))
        for tip_x, dx in ((center_x + 16, 1), (center_x - 16, -1)):
            arrow = QPolygonF(
                [
                    QPointF(tip_x, y),
                    QPointF(tip_x - dx * 8, y - 4.5),
                    QPointF(tip_x - dx * 8, y + 4.5),
                ]
            )
            painter.setBrush(QColor("#FFFFFF"))
            painter.setPen(QColor("#FFFFFF"))
            painter.drawPolygon(arrow)

    def _draw_box(self, painter: QPainter, item: TopologyItem, box: QRectF) -> None:
        color = QColor(item.color)
        fill = QColor(color)
        fill.setAlpha(46)
        path = QPainterPath()
        path.addRoundedRect(box, 12, 12)
        painter.fillPath(path, fill)
        painter.setPen(QPen(color, 1.8))
        painter.strokePath(path, painter.pen())

        # Petit écran du service, à cheval sur la bordure supérieure.
        monitor = icons.pixmap("monitor", 26, item.color)
        monitor_x = int(box.center().x() - monitor.width() / 2)
        painter.drawPixmap(monitor_x, int(box.top() - 13), monitor)

        scale = max(0.82, min(1.1, self.width() / 1150))
        painter.setPen(QColor("#FFFFFF" if self._theme == "dark" else "#17293F"))
        name_font = QFont(painter.font())
        name_font.setBold(True)
        name_font.setPixelSize(max(12, int(15.5 * scale)))
        painter.setFont(name_font)
        painter.drawText(
            QRectF(box.left(), box.top() + 27, box.width(), 20),
            Qt.AlignmentFlag.AlignCenter,
            item.name,
        )

        painter.setPen(QColor("#D7E3F2" if self._theme == "dark" else "#4A6076"))
        detail_font = QFont(painter.font())
        detail_font.setBold(False)
        detail_font.setPixelSize(max(11, int(13.5 * scale)))
        painter.setFont(detail_font)
        text = f"{item.network}\n{item.hosts_label}"
        painter.drawText(
            QRectF(box.left() + 4, box.top() + 50, box.width() - 8, 36),
            Qt.AlignmentFlag.AlignCenter,
            text,
        )
