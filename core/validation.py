"""Validation des saisies utilisateur."""

import re
from collections.abc import Sequence
from ipaddress import (
    AddressValueError,
    IPv4Address,
    IPv4Network,
    IPv6Address,
)

from models.department import Department


class ValidationError(ValueError):
    """Saisie invalide ; le message est destiné à l'utilisateur."""


class CapacityError(ValidationError):
    """Le réseau principal est trop petit pour les besoins demandés."""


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


def parse_ipv6_address(text: str) -> IPv6Address:
    """Convertit un texte en adresse IPv6."""
    try:
        return IPv6Address(text.strip())
    except AddressValueError as error:
        raise ValidationError(f"Adresse IPv6 invalide : « {text.strip()} »") from error


def parse_ipv6_input(text: str) -> tuple[IPv6Address, int | None]:
    """Analyse ``IP`` ou ``IP/préfixe`` en IPv6.

    Retourne l'adresse et le préfixe (None si non précisé), compris
    entre 0 et 128.
    """
    parts = re.split(r"\s*/\s*", text.strip())
    if parts == [""]:
        raise ValidationError("Veuillez saisir une adresse IPv6.")
    if len(parts) > 2:
        raise ValidationError("Format attendu : 2001:db8::1/64")

    address = parse_ipv6_address(parts[0])
    if len(parts) == 1:
        return address, None
    if not re.fullmatch(r"[0-9]{1,3}", parts[1] or ""):
        raise ValidationError(f"Préfixe IPv6 invalide : « {parts[1]} »")
    prefix = int(parts[1])
    if prefix > 128:
        raise ValidationError("Le préfixe IPv6 doit être compris entre 0 et 128.")
    return address, prefix


def parse_network(text: str) -> IPv4Network:
    """Analyse un réseau principal ; le préfixe est obligatoire."""
    address, prefix = parse_ipv4_input(text)
    if prefix is None:
        raise ValidationError("Précisez le préfixe du réseau, ex. 192.168.10.0/24.")
    network = IPv4Network((address, prefix), strict=False)
    if network.network_address != address:
        raise ValidationError(
            f"{address}/{prefix} n'est pas une adresse réseau. "
            f"Vouliez-vous dire {network} ?"
        )
    return network


def validate_positive_int(value: int, label: str) -> None:
    """Refuse tout ce qui n'est pas un entier supérieur ou égal à 1."""
    if type(value) is not int or value < 1:
        raise ValidationError(f"{label} doit être un entier positif.")


def validate_departments(departments: Sequence[Department]) -> None:
    """Liste non vide, sans nom ni VLAN en double."""
    if not departments:
        raise ValidationError("Ajoutez au moins un département.")
    names: set[str] = set()
    vlans: set[int] = set()
    for department in departments:
        name = department.name.strip().casefold()
        if name in names:
            raise ValidationError(f"Département en double : « {department.name} ».")
        names.add(name)
        if department.vlan_id is None:
            continue
        if department.vlan_id in vlans:
            raise ValidationError(f"VLAN en double : {department.vlan_id}.")
        vlans.add(department.vlan_id)
