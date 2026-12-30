"""Page Concepteur de topologie : canevas libre d'équipements reliés.

Ajout de routeurs, switches, serveurs et clients par palette, déplacement
libre, liens entre équipements (mode liaison), interfaces associées à un
VLAN et une adresse IP (avec le réseau correspondant dans le plan courant),
schéma sauvegardé avec le projet et exportable en PNG/SVG.

Toute la logique métier vit dans ``models.topology`` ; cette vue ne fait
que présenter et faire circuler les modifications.
"""

from ipaddress import IPv4Interface
from pathlib import Path

from PySide6.QtCore import QEvent, QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import (
    QFileDialog,
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsObject,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models.plan import AddressPlan
from models.topology import Device, DeviceKind, Topology, parse_interface_ip
from ui import icons
from ui.components.cards import Card, error_label, icon_label

_KIND_ICON = {
    DeviceKind.ROUTER: "router",
    DeviceKind.SWITCH: "switch",
    DeviceKind.SERVER: "server",
    DeviceKind.CLIENT: "monitor",
}
_KIND_COLOR = {
    DeviceKind.ROUTER: "#2E96F0",
    DeviceKind.SWITCH: "#2CD566",
    DeviceKind.SERVER: "#F5A623",
    DeviceKind.CLIENT: "#9B7FE0",
}
_DEVICE_W = 132.0
_DEVICE_H = 68.0
_IP_EDIT_STYLE = "QLineEdit { padding: 1px 4px; font-size: 11px; }"
# Palettes du canevas selon le thème de l'interface.
_PALETTES = {
    "dark": {
        "scene_bg": "#0B1D37", "grid": "#16283F", "box": "#11283F",
        "box_sel": "#173354", "name": "#E6EEF8", "kind": "#8FA6C3",
        "hint": "#5A7CA3", "link": "#7FA8D0", "link_sel": "#2E96F0",
        "label": "#A9BED6", "preview": "#2E96F0", "export_bg": "#0B1D37",
        "spin_bg": "#0B1D37", "spin_fg": "#DCE7F5", "spin_border": "#22436B",
    },
    "light": {
        "scene_bg": "#EAF1F8", "grid": "#D3E0EE", "box": "#FFFFFF",
        "box_sel": "#E3EEFA", "name": "#17293F", "kind": "#647B94",
        "hint": "#7C93AC", "link": "#5B84AD", "link_sel": "#1F86E0",
        "label": "#4A719C", "preview": "#1F86E0", "export_bg": "#EAF1F8",
        "spin_bg": "#FFFFFF", "spin_fg": "#17293F", "spin_border": "#C3D2E4",
    },
}


def _spin_style(pal: dict) -> str:
    """Style des champs VLAN du panneau, selon la palette du thème."""
    return (
        "QSpinBox { background-color: " + pal["spin_bg"]
        + "; color: " + pal["spin_fg"] + "; font-size: 11px;"
        " border: 1px solid " + pal["spin_border"]
        + "; border-radius: 6px; padding: 1px 4px; }"
    )


class _DesignerScene(QGraphicsScene):
    """Scène du canevas : fond sombre quadrillé, délègue les touches."""

    page: "TopologyDesignerView | None" = None

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:  # noqa: N802
        super().drawBackground(painter, rect)
        grid = self.page._pal["grid"] if self.page is not None else "#16283F"
        painter.setPen(QColor(grid))
        step = 40.0
        left = int(rect.left() // step * step)
        top = int(rect.top() // step * step)
        x = float(left)
        while x <= rect.right():
            painter.drawLine(x, rect.top(), x, rect.bottom())
            x += step
        y = float(top)
        while y <= rect.bottom():
            painter.drawLine(rect.left(), y, rect.right(), y)
            y += step

    def keyPressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        if self.page is not None and self.page.handle_canvas_key(event.key()):
            event.accept()
            return
        super().keyPressEvent(event)


class _DeviceItem(QGraphicsObject):
    """Équipement déplaçable sur le canevas (icône, nom, type)."""

    def __init__(self, page: "TopologyDesignerView", device: Device) -> None:
        super().__init__()
        self._page = page
        self.device = device
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable)
        self.setPos(device.x, device.y)

        self._icon_item = QGraphicsPixmapItem(self)
        self._name_item = QGraphicsSimpleTextItem(self)
        self._kind_item = QGraphicsSimpleTextItem(self)
        name_font = QFont()
        name_font.setPixelSize(13)
        name_font.setBold(True)
        self._name_item.setFont(name_font)
        self._name_item.setBrush(QColor(self._page._pal["name"]))
        kind_font = QFont()
        kind_font.setPixelSize(10)
        self._kind_item.setFont(kind_font)
        self._kind_item.setBrush(QColor(self._page._pal["kind"]))
        self.refresh()

    def refresh(self) -> None:
        """Repositionne icône et textes (nom/type à jour)."""
        color = _KIND_COLOR[self.device.kind]
        # Icônes d'équipements en couleurs d'origine (SVG détaillés)
        self._icon_item.setPixmap(icons.pixmap(_KIND_ICON[self.device.kind], 30))
        icon_rect = self._icon_item.boundingRect()
        self._icon_item.setPos(-icon_rect.width() / 2, -_DEVICE_H / 2 + 3)
        self._name_item.setText(self.device.name)
        name_rect = self._name_item.boundingRect()
        self._name_item.setPos(-name_rect.width() / 2, 4)
        self._kind_item.setText(self.device.kind.value.upper())
        kind_rect = self._kind_item.boundingRect()
        self._kind_item.setPos(-kind_rect.width() / 2, _DEVICE_H / 2 - 16)
        self.update()

    def boundingRect(self) -> QRectF:  # noqa: N802 (API Qt)
        return QRectF(-_DEVICE_W / 2 - 3, -_DEVICE_H / 2 - 3, _DEVICE_W + 6, _DEVICE_H + 6)

    def shape(self):  # noqa: N802 (API Qt)
        from PySide6.QtGui import QPainterPath

        path = QPainterPath()
        path.addRoundedRect(-_DEVICE_W / 2, -_DEVICE_H / 2, _DEVICE_W, _DEVICE_H, 10, 10)
        return path

    def paint(self, painter: QPainter, option, widget=None) -> None:  # noqa: N802
        from PySide6.QtGui import QPainterPath

        path = QPainterPath()
        path.addRoundedRect(-_DEVICE_W / 2, -_DEVICE_H / 2, _DEVICE_W, _DEVICE_H, 10, 10)
        color = _KIND_COLOR[self.device.kind]
        pal = self._page._pal
        painter.setBrush(QColor(pal["box_sel"] if self.isSelected() else pal["box"]))
        painter.setPen(QPen(QColor(color), 3 if self.isSelected() else 2))
        painter.drawPath(path)
        if self.isSelected():
            glow = QPainterPath()
            glow.addRoundedRect(
                -_DEVICE_W / 2 - 4, -_DEVICE_H / 2 - 4, _DEVICE_W + 8, _DEVICE_H + 8, 12, 12
            )
            painter.setPen(QPen(QColor(color), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(glow)

    def itemChange(self, change, value):  # noqa: N802 (API Qt)
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.device.x = float(value.x())
            self.device.y = float(value.y())
            self._page._refresh_link_items()
        return super().itemChange(change, value)

    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        if self._page._link_mode:
            self._page._on_link_click(self)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (API Qt)
        self._page.select_device(self.device.id, focus_name=True)
        super().mouseDoubleClickEvent(event)


class _LinkItem(QGraphicsLineItem):
    """Lien entre deux équipements, avec étiquette VLAN éventuelle."""

    def __init__(
        self,
        page: "TopologyDesignerView",
        device_a: int,
        iface_a: str,
        device_b: int,
        iface_b: str,
    ) -> None:
        super().__init__()
        self._page = page
        self.device_a, self.iface_a = device_a, iface_a
        self.device_b, self.iface_b = device_b, iface_b
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self._label = QGraphicsSimpleTextItem("", self)
        font = QFont()
        font.setPixelSize(10)
        self._label.setFont(font)
        self._label.setBrush(QColor(page._pal["label"]))
        self.update_geometry()

    def update_geometry(self) -> None:
        item_a = self._page._items.get(self.device_a)
        item_b = self._page._items.get(self.device_b)
        if item_a is None or item_b is None:
            return
        self.setLine(QLineF(item_a.pos(), item_b.pos()))
        self._label.setText(
            self._page._link_label(
                self.device_a, self.iface_a, self.device_b, self.iface_b
            )
        )
        line = self.line()
        rect = self._label.boundingRect()
        self._label.setPos(
            (line.x1() + line.x2()) / 2 - rect.width() / 2,
            (line.y1() + line.y2()) / 2 - rect.height() - 4,
        )

    def paint(self, painter: QPainter, option, widget=None) -> None:  # noqa: N802
        pal = self._page._pal
        if self.isSelected():
            painter.setPen(QPen(QColor(pal["link_sel"]), 3))
        else:
            painter.setPen(QPen(QColor(pal["link"]), 2))
        painter.drawLine(self.line())


class TopologyDesignerView(QWidget):
    """Concepteur de topologie : palette, canevas, propriétés d'interfaces."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = "dark"
        self._topology = Topology()
        self._items: dict[int, _DeviceItem] = {}
        self._link_items: list[_LinkItem] = []
        self._repo = None
        self._project_id: int | None = None
        self._plan: AddressPlan | None = None
        self._link_mode = False
        self._link_source: _DeviceItem | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("topology", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Concepteur de topologie")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "Dessinez routeurs, switches, serveurs et clients, reliez-les, "
            "puis associez VLAN et adresses IP à leurs interfaces"
        )
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        self._export_png_button = QPushButton("Exporter en PNG")
        self._export_png_button.setObjectName("GhostButton")
        self._export_png_button.setIcon(icons.qicon("upload", "#7FA8D0", 16))
        self._export_png_button.clicked.connect(self.export_png)
        header.addWidget(self._export_png_button)
        self._export_svg_button = QPushButton("Exporter en SVG")
        self._export_svg_button.setObjectName("GhostButton")
        self._export_svg_button.setIcon(icons.qicon("upload", "#7FA8D0", 16))
        self._export_svg_button.clicked.connect(self.export_svg)
        header.addWidget(self._export_svg_button)
        layout.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self._palette_card())
        body.addWidget(self._canvas_card(), stretch=1)
        body.addWidget(self._properties_card())
        layout.addLayout(body, stretch=1)

    # -- construction ---------------------------------------------------------

    @property
    def _pal(self) -> dict:
        """Palette de couleurs du canevas selon le thème courant."""
        return _PALETTES.get(self._theme, _PALETTES["dark"])

    def set_theme(self, theme: str) -> None:
        """Bascule la palette du canevas (fond, cases, textes, liens)."""
        self._theme = theme
        pal = self._pal
        self._scene.setBackgroundBrush(QColor(pal["scene_bg"]))
        self._empty_hint.setBrush(QColor(pal["hint"]))
        pen = QPen(QColor(pal["preview"]), 2)
        pen.setStyle(Qt.PenStyle.DashLine)
        self._preview.setPen(pen)
        self._rebuild()

    def _palette_card(self) -> Card:
        card = Card("Équipements", "plus")
        root = card.root
        self._add_buttons: dict[DeviceKind, QPushButton] = {}
        for kind in DeviceKind:
            button = QPushButton(f"{kind.value}")
            button.setObjectName("OutlineButton")
            button.setIcon(icons.qicon(_KIND_ICON[kind], None, 18))
            button.clicked.connect(
                lambda _checked=False, k=kind: self.add_device(k)
            )
            self._add_buttons[kind] = button
            root.addWidget(button)

        separator = QLabel()
        separator.setFixedHeight(1)
        separator.setStyleSheet("background-color: #22436B;")
        root.addSpacing(6)
        root.addWidget(separator)
        root.addSpacing(6)

        self._link_button = QPushButton("Mode liaison")
        self._link_button.setObjectName("OutlineButton")
        self._link_button.setCheckable(True)
        self._link_button.setIcon(icons.qicon("share", "#7FA8D0", 18))
        self._link_button.toggled.connect(self._set_link_mode)
        root.addWidget(self._link_button)

        delete_button = QPushButton("Supprimer la sélection")
        delete_button.setObjectName("OutlineButton")
        delete_button.setIcon(icons.qicon("trash", "#F87171", 18))
        delete_button.clicked.connect(self.delete_selected)
        root.addWidget(delete_button)

        hint = QLabel(
            "Glissez les équipements pour les déplacer. En mode liaison, "
            "cliquez un équipement puis un autre pour les relier. "
            "Double-cliquez un équipement pour le renommer. "
            "Touche Suppr : supprimer la sélection."
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        root.addWidget(hint)
        root.addStretch(1)
        return card

    def _canvas_card(self) -> Card:
        card = Card("Schéma réseau", "topology")
        self._scene = _DesignerScene(-800, -450, 1600, 900)
        self._scene.page = self
        self._scene.setBackgroundBrush(QColor(self._pal["scene_bg"]))
        self._scene.selectionChanged.connect(self._on_selection_changed)

        self._empty_hint = QGraphicsSimpleTextItem(
            "Aucun équipement — ajoutez-en avec la palette."
        )
        hint_font = QFont()
        hint_font.setPixelSize(15)
        self._empty_hint.setFont(hint_font)
        self._empty_hint.setBrush(QColor(self._pal["hint"]))
        hint_rect = self._empty_hint.boundingRect()
        self._empty_hint.setPos(-hint_rect.width() / 2, -10)
        self._scene.addItem(self._empty_hint)

        self._preview = QGraphicsLineItem()
        preview_pen = QPen(QColor(self._pal["preview"]), 2)
        preview_pen.setStyle(Qt.PenStyle.DashLine)
        self._preview.setPen(preview_pen)
        self._preview.setVisible(False)
        self._scene.addItem(self._preview)

        self.canvas_view = QGraphicsView(self._scene)
        self.canvas_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.canvas_view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.canvas_view.viewport().installEventFilter(self)
        card.root.addWidget(self.canvas_view)
        return card

    def _properties_card(self) -> Card:
        card = Card("Propriétés", "gear")
        card.setFixedWidth(420)
        root = card.root

        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("Nom :"))
        self._name_edit = QLineEdit()
        self._name_edit.setEnabled(False)
        self._name_edit.editingFinished.connect(self._on_name_edited)
        name_row.addWidget(self._name_edit, stretch=1)
        root.addLayout(name_row)

        self._kind_label = QLabel("Type : —")
        self._kind_label.setObjectName("Muted")
        root.addWidget(self._kind_label)
        root.addSpacing(6)

        self._ifaces_table = QTableWidget(0, 4)
        self._ifaces_table.setHorizontalHeaderLabels(
            ["Interface", "VLAN", "Adresse IP", "Relié à"]
        )
        self._ifaces_table.verticalHeader().setVisible(False)
        self._ifaces_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._ifaces_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        header = self._ifaces_table.horizontalHeader()
        header.setMinimumSectionSize(48)
        for column, width in enumerate((122, 62, 118)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
            self._ifaces_table.setColumnWidth(column, width)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self._ifaces_table.currentCellChanged.connect(
            lambda *_a: self._refresh_ip_hint()
        )
        root.addWidget(self._ifaces_table)

        iface_buttons = QHBoxLayout()
        self._add_iface_button = QPushButton("Ajouter une interface")
        self._add_iface_button.setObjectName("GhostButton")
        self._add_iface_button.setEnabled(False)
        self._add_iface_button.clicked.connect(self._on_add_interface)
        iface_buttons.addWidget(self._add_iface_button)
        self._remove_iface_button = QPushButton("Retirer l'interface")
        self._remove_iface_button.setObjectName("GhostButton")
        self._remove_iface_button.setEnabled(False)
        self._remove_iface_button.clicked.connect(self._on_remove_interface)
        iface_buttons.addWidget(self._remove_iface_button)
        root.addLayout(iface_buttons)

        self._ip_hint = QLabel("")
        self._ip_hint.setObjectName("Muted")
        self._ip_hint.setWordWrap(True)
        root.addWidget(self._ip_hint)

        self._panel_error = error_label()
        root.addWidget(self._panel_error)
        root.addStretch(1)
        return card

    # -- API publique (tests, fenêtre principale) --------------------------------

    def topology(self) -> Topology:
        return self._topology

    def set_repository(self, repository) -> None:
        """Branche la persistance et charge le schéma autonome."""
        self._repo = repository
        self.load_for_project(None)

    def load_for_project(self, project_id: int | None) -> None:
        """Charge le schéma du projet (vide s'il n'en a pas encore)."""
        self._project_id = project_id
        data = self._repo.load_topology(project_id) if self._repo else None
        self._topology = Topology.from_dict(data) if data else Topology()
        self._set_link_mode(False)
        self._rebuild()

    def adopt_project(self, project_id: int) -> None:
        """Rattache le schéma autonome courant au projet nouvellement créé."""
        if self._project_id is not None or not self._topology.devices:
            self._project_id = project_id
            return
        if self._repo is not None:
            self._repo.adopt_topology(project_id)
        self._project_id = project_id

    def set_plan(self, plan: AddressPlan | None) -> None:
        """Plan courant : sert à situer les IP saisies (aide interfaces)."""
        self._plan = plan
        self._refresh_ip_hint()

    def add_device(self, kind: DeviceKind) -> int:
        """Ajoute un équipement à un emplacement libre ; retourne son id."""
        x, y = self._free_slot()
        device = self._topology.add_device(kind, x, y)
        item = _DeviceItem(self, device)
        self._scene.addItem(item)
        self._items[device.id] = item
        self._empty_hint.setVisible(False)
        self.select_device(device.id)
        visible = self.canvas_view.mapToScene(
            self.canvas_view.viewport().rect()
        ).boundingRect()
        if not visible.contains(QPointF(device.x, device.y)):
            self.canvas_view.centerOn(device.x, device.y)
        self._save()
        return device.id

    def connect_devices(self, device_a: int, device_b: int) -> bool:
        """Relie deux équipements par leurs premières interfaces libres."""
        if device_a == device_b:
            return False
        iface_a = self._topology.interface_for_link(device_a)
        iface_b = self._topology.interface_for_link(device_b)
        if iface_a is None or iface_b is None:
            return False
        self._topology.connect(device_a, iface_a.name, device_b, iface_b.name)
        self._scene.addItem(
            _LinkItem(self, device_a, iface_a.name, device_b, iface_b.name)
        )
        self._link_items = [
            item for item in self._scene.items() if isinstance(item, _LinkItem)
        ]
        self._fill_properties(self._selected_device())
        self._save()
        return True

    def select_device(self, device_id: int, focus_name: bool = False) -> None:
        self._scene.clearSelection()
        item = self._items.get(device_id)
        if item is not None:
            item.setSelected(True)
        if focus_name:
            self._name_edit.setFocus()
            self._name_edit.selectAll()

    def delete_selected(self) -> None:
        """Supprime les équipements/liens sélectionnés sur le canevas."""
        device_ids = [
            item.device.id
            for item in self._scene.selectedItems()
            if isinstance(item, _DeviceItem)
        ]
        for device_id in device_ids:
            self._topology.remove_device(device_id)
            item = self._items.pop(device_id, None)
            if item is not None:
                self._scene.removeItem(item)
        for item in list(self._scene.selectedItems()):
            if isinstance(item, _LinkItem):
                self._topology.disconnect(item.device_a, item.iface_a)
                self._scene.removeItem(item)
        self._link_items = [
            it for it in self._link_items if it.scene() is not None
        ]
        self._empty_hint.setVisible(not self._topology.devices)
        self._fill_properties(None)
        self._save()

    def handle_canvas_key(self, key: int) -> bool:
        """Touches du canevas (Suppr, Échap). Retourne True si traité."""
        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selected()
            return True
        if key == Qt.Key.Key_Escape and self._link_mode:
            self._link_button.setChecked(False)
            return True
        return False

    # -- exports --------------------------------------------------------------------

    def _render_rect(self) -> QRectF:
        rect = self._scene.itemsBoundingRect()
        if rect.isEmpty() or not self._topology.devices:
            rect = self._scene.sceneRect()
        return rect.adjusted(-30, -30, 30, 30)

    def export_png(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter le schéma", "topologie.png", "Image PNG (*.png)"
        )
        if not path:
            return
        rect = self._render_rect()
        scale = 2
        image = QImage(
            int(rect.width() * scale), int(rect.height() * scale), QImage.Format.Format_ARGB32
        )
        image.fill(QColor(self._pal["export_bg"]))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(scale, scale)
        painter.translate(-rect.x(), -rect.y())
        self._scene.render(painter)
        painter.end()
        if image.save(path):
            QMessageBox.information(self, "Schéma", f"Image enregistrée :\n{path}")

    def export_svg(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter le schéma", "topologie.svg", "Image SVG (*.svg)"
        )
        if not path:
            return
        from PySide6.QtCore import QSize

        rect = self._render_rect()
        generator = QSvgGenerator()
        generator.setFileName(path)
        generator.setSize(QSize(int(rect.width()), int(rect.height())))
        generator.setViewBox(rect)
        generator.setTitle("Schéma réseau — IP Architect")
        painter = QPainter(generator)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._scene.render(
            painter, QRectF(0, 0, rect.width(), rect.height()), rect
        )
        painter.end()

    # -- mode liaison -----------------------------------------------------------------

    def _set_link_mode(self, enabled: bool) -> None:
        self._link_mode = enabled
        self._link_source = None
        self._link_button.setChecked(enabled)
        self._preview.setVisible(False)
        cursor = (
            Qt.CursorShape.CrosshairCursor if enabled else Qt.CursorShape.ArrowCursor
        )
        self.canvas_view.viewport().setCursor(cursor)

    def _on_link_click(self, item: _DeviceItem) -> None:
        if self._link_source is None:
            self._link_source = item
            start = item.pos()
            self._preview.setLine(QLineF(start, start))
            self._preview.setVisible(True)
            return
        source, target = self._link_source, item
        self._link_source = None
        self._preview.setVisible(False)
        if source is not target:
            self.connect_devices(source.device.id, target.device.id)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 (API Qt)
        if watched is self.canvas_view.viewport():
            if event.type() == QEvent.Type.MouseMove and self._link_mode and self._link_source is not None:
                pos = self.canvas_view.mapToScene(event.pos())
                start = self._link_source.pos()
                self._preview.setLine(QLineF(start, pos))
            elif event.type() == QEvent.Type.MouseButtonRelease:
                self._save()
        return super().eventFilter(watched, event)

    # -- panneau de propriétés ---------------------------------------------------------

    def _selected_device(self) -> Device | None:
        try:
            selected = self._scene.selectedItems()
        except RuntimeError:  # scène en cours de destruction (fermeture)
            return None
        for item in selected:
            if isinstance(item, _DeviceItem):
                return item.device
        return None

    def _on_selection_changed(self) -> None:
        self._fill_properties(self._selected_device())

    def _fill_properties(self, device: Device | None) -> None:
        self._panel_error.hide()
        self._ifaces_table.setRowCount(0)
        self._ip_hint.setText("")
        self._add_iface_button.setEnabled(device is not None)
        self._remove_iface_button.setEnabled(device is not None)
        self._name_edit.setEnabled(device is not None)
        if device is None:
            self._name_edit.clear()
            self._kind_label.setText("Type : —")
            return
        self._name_edit.setText(device.name)
        self._kind_label.setText(f"Type : {device.kind.value}")

        for iface in device.interfaces:
            row = self._ifaces_table.rowCount()
            self._ifaces_table.insertRow(row)
            self._ifaces_table.setRowHeight(row, 36)

            name_item = QTableWidgetItem(iface.name)
            name_font = QFont()
            name_font.setPixelSize(10.5)
            name_item.setFont(name_font)
            name_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            )
            name_item.setToolTip(iface.name)
            self._ifaces_table.setItem(row, 0, name_item)

            vlan_spin = QSpinBox()
            vlan_spin.setRange(0, 4094)
            vlan_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            vlan_spin.setSpecialValueText("Aucun")
            vlan_spin.setValue(iface.vlan_id or 0)
            vlan_spin.setStyleSheet(_spin_style(self._pal))
            vlan_spin.valueChanged.connect(
                lambda value, d=device.id, n=iface.name: self._on_vlan_changed(d, n, value)
            )
            self._ifaces_table.setCellWidget(row, 1, vlan_spin)

            ip_edit = QLineEdit(iface.ip or "")
            ip_edit.setPlaceholderText("192.168.10.1/24")
            ip_edit.setStyleSheet(_IP_EDIT_STYLE)
            ip_edit.editingFinished.connect(
                lambda d=device.id, n=iface.name, e=ip_edit: self._on_ip_edited(d, n, e)
            )
            self._ifaces_table.setCellWidget(row, 2, ip_edit)

            peer_text = "—"
            if iface.linked:
                peer = self._topology.device(iface.peer_device_id)
                if peer is not None:
                    peer_text = f"{peer.name} · {iface.peer_interface}"
            peer_item = QTableWidgetItem(peer_text)
            peer_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            peer_item.setToolTip(peer_text)
            self._ifaces_table.setItem(row, 3, peer_item)
        if device.interfaces:
            self._ifaces_table.setCurrentCell(0, 0)
        self._refresh_ip_hint()

    def _on_name_edited(self) -> None:
        device = self._selected_device()
        if device is None:
            return
        try:
            self._topology.rename_device(device.id, self._name_edit.text())
        except ValueError as error:
            self._panel_error.setText(str(error))
            self._panel_error.show()
            self._name_edit.setText(device.name)
            return
        self._panel_error.hide()
        item = self._items.get(device.id)
        if item is not None:
            item.refresh()
        self._save()

    def _on_vlan_changed(self, device_id: int, iface_name: str, value: int) -> None:
        device = self._topology.device(device_id)
        iface = device.interface(iface_name) if device else None
        if iface is None:
            return
        iface.vlan_id = value or None
        self._refresh_link_items()
        self._save()

    def _on_ip_edited(self, device_id: int, iface_name: str, edit: QLineEdit) -> None:
        device = self._topology.device(device_id)
        iface = device.interface(iface_name) if device else None
        if iface is None:
            return
        text = edit.text().strip()
        if not text:
            iface.ip = None
            self._panel_error.hide()
        else:
            try:
                iface.ip = parse_interface_ip(text)
            except ValueError:
                self._panel_error.setText(
                    f"Adresse invalide : « {text} » (format IP/préfixe attendu)."
                )
                self._panel_error.show()
                edit.setText(iface.ip or "")
                return
            edit.setText(iface.ip)
            self._panel_error.hide()
        self._refresh_ip_hint()
        self._save()

    def _on_add_interface(self) -> None:
        device = self._selected_device()
        if device is None:
            return
        self._topology.add_interface(device.id)
        self._fill_properties(device)
        self._save()

    def _on_remove_interface(self) -> None:
        device = self._selected_device()
        row = self._ifaces_table.currentRow()
        if device is None or row < 0 or row >= len(device.interfaces):
            return
        iface_name = device.interfaces[row].name
        self._topology.remove_interface(device.id, iface_name)
        self._rebuild()
        self._save()

    def _refresh_ip_hint(self) -> None:
        device = self._selected_device()
        row = self._ifaces_table.currentRow()
        if device is None or row < 0 or row >= len(device.interfaces):
            self._ip_hint.setText("")
            return
        ip_text = device.interfaces[row].ip
        if not ip_text:
            self._ip_hint.setText("Adresse IP vide : l'interface n'a pas d'adresse.")
            return
        interface = IPv4Interface(ip_text)
        network = interface.network
        hint = f"{ip_text} → réseau {network}"
        if self._plan is not None:
            match = next(
                (p for p in self._plan.subnets if interface.ip in p.subnet.network),
                None,
            )
            if match is not None:
                hint += f" · sous-réseau du plan : « {match.subnet.name} » ({match.subnet.network})"
            else:
                hint += " · hors des sous-réseaux du plan courant"
        self._ip_hint.setText(hint)

    # -- liens : étiquettes et géométrie ------------------------------------------------

    def _link_label(
        self, device_a: int, iface_a: str, device_b: int, iface_b: str
    ) -> str:
        dev_a = self._topology.device(device_a)
        dev_b = self._topology.device(device_b)
        if dev_a is None or dev_b is None:
            return ""
        ia = dev_a.interface(iface_a)
        ib = dev_b.interface(iface_b)
        va = ia.vlan_id if ia else None
        vb = ib.vlan_id if ib else None
        if va and vb and va == vb:
            return f"VLAN {va}"
        if va or vb:
            return f"VLAN {va or '—'}/{vb or '—'}"
        return ""

    def _refresh_link_items(self) -> None:
        for item in self._link_items:
            item.update_geometry()

    # -- reconstruction / sauvegarde -------------------------------------------------------

    def _rebuild(self) -> None:
        for item in list(self._items.values()):
            self._scene.removeItem(item)
        for item in list(self._link_items):
            self._scene.removeItem(item)
        self._items = {}
        self._link_items = []
        for device in self._topology.devices:
            item = _DeviceItem(self, device)
            self._scene.addItem(item)
            self._items[device.id] = item
        for dev_a, iface_a, dev_b, iface_b in self._topology.links():
            link_item = _LinkItem(self, dev_a.id, iface_a.name, dev_b.id, iface_b.name)
            self._scene.addItem(link_item)
            self._link_items.append(link_item)
        self._empty_hint.setVisible(not self._topology.devices)
        self._preview.setVisible(False)
        self._link_source = None
        self._fill_properties(None)

    def _free_slot(self) -> tuple[float, float]:
        taken = [(d.x, d.y) for d in self._topology.devices]
        candidates = [
            (col * 150.0, row * 120.0)
            for row in range(-3, 4)
            for col in range(-3, 4)
        ]
        candidates.sort(key=lambda pos: (abs(pos[0]) + abs(pos[1]), pos[1], pos[0]))
        for x, y in candidates:
            if all(abs(x - tx) > 60 or abs(y - ty) > 60 for tx, ty in taken):
                return float(x), float(y)
        return 0.0, 0.0

    def showEvent(self, event) -> None:  # noqa: N802 (API Qt)
        super().showEvent(event)
        if not getattr(self, "_centered_once", False):
            self._centered_once = True
            if self._topology.devices:
                self.canvas_view.centerOn(self._scene.itemsBoundingRect().center())
            else:
                self.canvas_view.centerOn(0, 0)

    def _save(self) -> None:
        if self._repo is not None:
            self._repo.save_topology(self._project_id, self._topology.to_dict())
