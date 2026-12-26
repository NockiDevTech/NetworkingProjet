"""Point d'entrée d'IP Architect.

Phase 1 : calculateur IPv4 en console. L'interface PySide6 arrive en phase 3.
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


def main(argv: list[str] | None = None) -> int:
    """Lit une adresse (argument ou saisie) et affiche son analyse."""
    args = sys.argv[1:] if argv is None else argv
    try:
        text = " ".join(args) or input("Adresse IPv4 (ex. 192.168.1.10/24) : ")
        print(format_report(analyze(text)))
    except ValidationError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print()
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
