"""Tests de la saisie du réseau principal."""

import pytest

from core.validation import ValidationError, parse_network


@pytest.mark.parametrize("text", ["10.0.0.0/8", "10.0.0.0 255.0.0.0"])
def test_reseau_valide(text):
    assert str(parse_network(text)) == "10.0.0.0/8"


@pytest.mark.parametrize("text", ["192.168.10.0", "192.168.10.5/24", "", "abc/24"])
def test_reseau_invalide(text):
    with pytest.raises(ValidationError):
        parse_network(text)


def test_suggestion_dans_le_message():
    with pytest.raises(ValidationError, match="192.168.10.0/24"):
        parse_network("192.168.10.5/24")
