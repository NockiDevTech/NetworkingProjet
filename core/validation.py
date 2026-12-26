"""Validation des saisies utilisateur."""

import re
from ipaddress import AddressValueError, IPv4Address


class ValidationError(ValueError):
    """Saisie invalide ; le message est destiné à l'utilisateur."""


def parse_address(text: str) -> IPv4Address:
    """Convertit un texte en adresse IPv4."""
    try:
        return IPv4Address(text.strip())
    except AddressValueError as error:
        raise ValidationError(f"Adresse IPv4 invalide : « {text.strip()} ».") from error


def parse_prefix(text: str) -> int:
    """Accepte un préfixe (``24``) ou un masque décimal (``255.255.255.0``)."""
    text = text.strip()
    if re.fullmatch(r"[0-9]{1,2}", text):
        prefix = int(text)
        if prefix <= 32:
            return prefix
        raise ValidationError("Le préfixe doit être compris entre 0 et 32.")

    if "." in text:
        mask = int(parse_address(text))
        host_bits = mask ^ 0xFFFFFFFF
        # Un masque valide est une suite de 1 suivie d'une suite de 0.
        if host_bits & (host_bits + 1) == 0:
            return 32 - host_bits.bit_length()
        raise ValidationError(f"Masque non contigu ou inversé : « {text} ».")

    raise ValidationError(f"Préfixe invalide : « {text} ».")


def parse_ipv4_input(text: str) -> tuple[IPv4Address, int | None]:
    """Analyse ``IP``, ``IP/préfixe``, ``IP/masque`` ou ``IP masque``.

    Retourne l'adresse et le préfixe (None si non précisé).
    """
    parts = re.split(r"\s*/\s*|\s+", text.strip())
    if parts == [""]:
        raise ValidationError("Veuillez saisir une adresse IPv4.")
    if len(parts) > 2:
        raise ValidationError("Format attendu : 192.168.1.10/24")

    address = parse_address(parts[0])
    prefix = parse_prefix(parts[1]) if len(parts) == 2 else None
    return address, prefix
