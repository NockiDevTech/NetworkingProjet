"""Point d'entrée d'IP Architect.

- ``python main.py`` : lance l'interface graphique (Phase 3).
- ``python main.py 192.168.1.10/24`` : analyse IPv4 en console.

Si PySide6 n'est pas installé, le lancement graphique retombe sur le
calculateur console interactif.
"""

import sys

from core.ipv4 import analyze
from core.validation import ValidationError
from models.network import IPv4Details


def format_report(details: IPv4Details) -> str:
    """Met en forme le résultat pour l'affichage console."""
    prefix_note = " (déduit de la classe)" if details.prefix_assumed else ""
    rows = [
        ("Adresse IP", details.address),
        ("Adresse réseau", details.network_address),
        ("Adresse broadcast", details.broadcast or "aucune (/31 ou /32)"),
        ("Masque décimal", details.netmask),
        ("Masque binaire", details.netmask_binary),
        ("Préfixe CIDR", f"/{details.prefix}{prefix_note}"),
        ("Nombre d'adresses", f"{details.total_addresses:,}".replace(",", " ")),
        ("Adresses utilisables", f"{details.usable_hosts:,}".replace(",", " ")),
        ("Première utilisable", details.first_usable),
        ("Dernière utilisable", details.last_usable),
        ("Classe historique", details.address_class),
        ("Type d'adresse", details.address_type.value),
    ]
    return "\n".join(f"{label:<22}: {value}" for label, value in rows)


def _run_cli(text: str) -> int:
    """Analyse une adresse IPv4 en console ; retourne le code de sortie."""
    try:
        print(format_report(analyze(text)))
    except ValidationError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    """Lance le GUI sans argument, sinon le calculateur console."""
    args = sys.argv[1:] if argv is None else argv
    if args:
        return _run_cli(" ".join(args))

    try:
        from ui.main_window import run_app
    except ImportError:
        print(
            "PySide6 introuvable : lancez « pip install -r requirements.txt » "
            "pour l'interface graphique. Calculateur console :",
            file=sys.stderr,
        )
        try:
            text = input("Adresse IPv4 (ex. 192.168.1.10/24) : ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 1
        return _run_cli(text)
    return run_app([])

if __name__ == "__main__":
    sys.exit(main())
