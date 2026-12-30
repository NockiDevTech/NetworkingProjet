"""Modèle d'un département et de ses besoins en adresses."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Department:
    """Besoin réseau d'un département (entrée des planificateurs)."""

    name: str
    host_count: int
    vlan_id: int | None = None
    dhcp: bool = False
    building: str | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Le nom du département est obligatoire.")
        # bool est un sous-type de int : on le refuse explicitement.
        if type(self.host_count) is not int or self.host_count < 1:
            raise ValueError("Le nombre d'équipements doit être un entier positif.")
        if self.vlan_id is not None and (
            type(self.vlan_id) is not int or not 1 <= self.vlan_id <= 4094
        ):
            raise ValueError("L'identifiant de VLAN doit être compris entre 1 et 4094.")
        if self.building is not None:
            if not self.building.strip():
                raise ValueError("Le bâtiment du département est vide.")
            object.__setattr__(self, "building", self.building.strip())
