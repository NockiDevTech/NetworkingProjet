"""Délégués d'édition des tableaux modifiables.

``EditableCellDelegate`` équipe les cellules éditables d'un éditeur
pleinement lisible. Sans lui, le QSS global des ``QLineEdit``
(padding vertical de 9 px, adapté aux champs de formulaire)
s'applique aussi à l'éditeur de cellule créé par le délégué par
défaut : enfermé dans la hauteur d'une ligne de tableau, le texte
saisi est tronqué verticalement et pratiquement invisible pendant
l'édition — il ne réapparaît qu'une fois la cellule validée.
L'éditeur reçoit donc son propre style (padding minimal, texte blanc
sur fond bleu nuit, bordure bleue, palette forcée) et occupe toute
la cellule.
"""

from PySide6.QtCore import QModelIndex
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QLineEdit,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QWidget,
)


class EditableCellDelegate(QStyledItemDelegate):
    """Éditeur de cellule dont le texte reste entièrement visible."""

    EDITOR_STYLESHEET = (
        "QLineEdit {"
        " background-color: #0B1D37;"
        " color: #FFFFFF;"
        " border: 1px solid #2E96F0;"
        " border-radius: 6px;"
        " padding: 1px 8px;"
        " selection-background-color: #1B74D9;"
        " selection-color: #FFFFFF;"
        "}"
    )

    def __init__(self, table: QTableWidget) -> None:
        super().__init__(table)
        self._table = table

    def createEditor(
        self, parent: QWidget, option: QStyleOptionViewItem, index: QModelIndex
    ) -> QWidget:
        editor = super().createEditor(parent, option, index)
        if isinstance(editor, QLineEdit):
            palette = editor.palette()
            palette.setColor(QPalette.ColorRole.Base, QColor("#0B1D37"))
            palette.setColor(QPalette.ColorRole.Text, QColor("#FFFFFF"))
            palette.setColor(QPalette.ColorRole.WindowText, QColor("#FFFFFF"))
            palette.setColor(QPalette.ColorRole.Highlight, QColor("#1B74D9"))
            palette.setColor(
                QPalette.ColorRole.HighlightedText, QColor("#FFFFFF")
            )
            editor.setPalette(palette)
            editor.setStyleSheet(self.EDITOR_STYLESHEET)
        return editor

    def updateEditorGeometry(
        self, editor: QWidget, option: QStyleOptionViewItem, index: QModelIndex
    ) -> None:
        # Toute la cellule (et pas seulement la zone de texte réduite par
        # le padding des items) : le texte dispose de toute la hauteur.
        editor.setGeometry(self._table.visualRect(index).adjusted(1, 1, -1, -1))
