"""Chargement des icônes SVG de ``assets/icons/``.

Chaque SVG est monochrome (tracé blanc) : on le rend en pixmap puis on
recolore les pixels non transparents, ce qui permet d'obtenir l'icône
dans la couleur voulue (bleue au repos, blanche quand elle est
sélectionnée…). Pour remplacer une icône, il suffit de déposer un
nouveau fichier dans ``assets/icons/``.
"""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICONS_DIR = Path(__file__).resolve().parent.parent / "assets" / "icons"
RENDER_SCALE = 2  # sur-échantillonnage pour des icônes nettes


def _render(name: str, size: int) -> QPixmap:
    """Rend le SVG ``name`` en pixmap de ``size`` × ``size`` pixels."""
    path = ICONS_DIR / f"{name}.svg"
    target = size * RENDER_SCALE
    pixmap = QPixmap(target, target)
    pixmap.fill(QColor(0, 0, 0, 0))
    if not path.is_file():
        return pixmap
    renderer = QSvgRenderer(QByteArray(path.read_bytes()))
    if not renderer.isValid():
        return pixmap
    painter = QPainter(pixmap)
    try:
        renderer.render(painter)
    finally:
        painter.end()
    return pixmap.scaled(size, size)


def _recolor(pixmap: QPixmap, color: str) -> QPixmap:
    """Remplace la couleur des pixels opaques en gardant leur alpha."""
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    rgb = QColor(color)
    for y in range(image.height()):
        for x in range(image.width()):
            pixel = image.pixelColor(x, y)
            if pixel.alpha() > 0:
                image.setPixelColor(
                    x, y, QColor(rgb.red(), rgb.green(), rgb.blue(), pixel.alpha())
                )
    return QPixmap.fromImage(image)


def render_svg_file(path: Path, width: int, height: int) -> QPixmap:
    """Rend un SVG quelconque (ex. illustration d'en-tête) en pixmap."""
    pixmap = QPixmap(width * RENDER_SCALE, height * RENDER_SCALE)
    pixmap.fill(QColor(0, 0, 0, 0))
    if path.is_file():
        renderer = QSvgRenderer(QByteArray(path.read_bytes()))
        if renderer.isValid():
            painter = QPainter(pixmap)
            try:
                renderer.render(painter)
            finally:
                painter.end()
    return pixmap.scaled(width, height)


@lru_cache(maxsize=512)
def pixmap(name: str, size: int = 22, color: str | None = None) -> QPixmap:
    """Pixmap d'une icône, éventuellement recolorée."""
    rendered = _render(name, size)
    return _recolor(rendered, color) if color else rendered


def qicon(name: str, color: str | None = None, size: int = 22) -> QIcon:
    """QIcon prêt à poser sur un bouton."""
    return QIcon(pixmap(name, size, color))


def asset_pixmap(name: str, size: int) -> QPixmap:
    """Pixmap d'une image de ``assets/`` (ex. app-icon.png), mise à l'échelle."""
    pixmap = QPixmap(str(ICONS_DIR.parent / name))
    if pixmap.isNull():
        return QPixmap(size, size)
    return pixmap.scaled(
        size, size, Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def asset_qicon(name: str) -> QIcon:
    """QIcon depuis une image de ``assets/`` (ex. app-icon.png, fenêtre)."""
    return QIcon(str(ICONS_DIR.parent / name))


@lru_cache(maxsize=64)
def dot_pixmap(color: str, size: int = 13) -> QPixmap:
    """Pastille colorée utilisée devant le nom des services."""
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(color))
        painter.setPen(QColor(0, 0, 0, 0))
        margin = 1.5
        painter.drawEllipse(int(margin), int(margin), int(size - 2 * margin), int(size - 2 * margin))
    finally:
        painter.end()
    return pixmap
