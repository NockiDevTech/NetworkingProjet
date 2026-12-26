"""Panneau « détail du calcul » : étapes dépliables sous les résultats.

Le texte provient de ``core.explain`` (aucun calcul ici) : le panneau
se contente d'afficher/masquer les étapes, en police monoespacée pour
garder l'alignement du binaire. Le texte est sélectionnable/copiable
pour réviser hors de l'application.
"""

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from ui import icons

_STYLE = (
    "QPlainTextEdit { background-color: #0B1D37; color: #DCE7F5;"
    " border: 1px solid #22436B; border-radius: 10px; padding: 10px;"
    " selection-background-color: #1B4F8A; }"
)


class ExplanationPanel(QWidget):
    """Bouton « Voir le détail du calcul » + bloc de texte dépliable."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.toggle_button = QPushButton("Voir le détail du calcul")
        self.toggle_button.setObjectName("GhostButton")
        self.toggle_button.setIcon(icons.qicon("file-text", "#7FA8D0", 16))
        self.toggle_button.clicked.connect(self._toggle)
        layout.addWidget(self.toggle_button)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setFixedHeight(280)
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPixelSize(12)
        self.text_edit.setFont(font)
        self.text_edit.setStyleSheet(_STYLE)
        self.text_edit.setVisible(False)
        layout.addWidget(self.text_edit)

        self.setVisible(False)

    def set_text(self, text: str | None) -> None:
        """Affiche le panneau avec ``text`` (replié) ou le masque si vide."""
        if not text:
            self.text_edit.clear()
            self.text_edit.setVisible(False)
            self.setVisible(False)
            return
        self.text_edit.setPlainText(text)
        self.text_edit.setVisible(False)
        self.toggle_button.setText("Voir le détail du calcul")
        self.setVisible(True)

    def _toggle(self) -> None:
        visible = not self.text_edit.isVisible()
        self.text_edit.setVisible(visible)
        self.toggle_button.setText(
            "Masquer le détail du calcul" if visible else "Voir le détail du calcul"
        )
