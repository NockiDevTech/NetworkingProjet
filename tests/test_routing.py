"""Tests du planificateur de routage : modèle, moteur, Cisco, persistance."""

import pytest

from core.routing import build_entries, connected_networks, reachability
from database.connection import connect
from database.repositories import ProjectRepository
from models.department import Department
from models.project import Building, NetworkProject
from models.routing import (
    RoutingData,
    StaticRoute,
    parse_destination,
    parse_next_hop,
)
from models.topology import DeviceKind, Topology
from services.config_routing import all_configs, router_config


def _two_routers():
    """R1 (.10/.20) relié à R2 (.20/.30) : le cas d'école inter-VLAN."""
    topo = Topology()
    r1 = topo.add_device(DeviceKind.ROUTER)
    r2 = topo.add_device(DeviceKind.ROUTER)
    topo.rename_device(r1.id, "R1")
    topo.rename_device(r2.id, "R2")
    topo.connect(r1.id, "GigabitEthernet0/1", r2.id, "GigabitEthernet0/0")
    r1.interfaces[0].ip = "192.168.10.1/24"
    r1.interfaces[1].ip = "192.168.20.1/24"
    r2.interfaces[0].ip = "192.168.20.2/24"
    r2.interfaces[1].ip = "192.168.30.1/24"
    return topo, r1, r2


# -- modèle ---------------------------------------------------------------------


def test_parse_destination_and_next_hop():
    assert parse_destination("192.168.20.5/24") == "192.168.20.0/24"
    assert parse_destination("192.168.20.5") == "192.168.20.5/32"
    assert parse_next_hop("192.168.10.2") == "192.168.10.2"
    with pytest.raises(ValueError):
        parse_destination("nimp")
    with pytest.raises(ValueError):
        parse_next_hop("192.168.10.999")


def test_routing_data_add_and_duplicates():
    data = RoutingData()
    route = data.add_route(1, "192.168.30.0/24", "192.168.20.2")
    assert route.destination == "192.168.30.0/24"
    with pytest.raises(ValueError):
        data.add_route(1, "192.168.30.0/24", "192.168.20.9")
    default = data.add_route(1, "0.0.0.0/0", "192.168.20.2")
    assert default.is_default
    with pytest.raises(ValueError):
        data.add_route(1, "0.0.0.0/0", "192.168.20.9")
    # Un autre routeur peut avoir les mêmes destinations.
    data.add_route(2, "192.168.30.0/24", "192.168.20.1")
    assert len(data.routes_for(1)) == 2
    assert len(data.routes_for(2)) == 1


def test_routing_data_roundtrip_and_prune():
    data = RoutingData()
    data.add_route(1, "192.168.30.0/24", "192.168.20.2")
    data.add_route(9, "10.0.0.0/8", "192.168.20.2")
    restored = RoutingData.from_dict(data.to_dict())
    assert [(r.device_id, r.destination) for r in restored.routes] == [
        (1, "192.168.30.0/24"),
        (9, "10.0.0.0/8"),
    ]
    restored.prune({1})
    assert [r.device_id for r in restored.routes] == [1]
    assert RoutingData.from_dict(None).routes == []
    assert RoutingData.from_dict({"routes": [{"device_id": "x"}]}).routes == []


# -- routes connectées et vérification -------------------------------------------


def test_connected_networks_and_entries():
    topo, r1, _r2 = _two_routers()
    networks = connected_networks(r1)
    assert [str(n) for n, _ in networks] == ["192.168.10.0/24", "192.168.20.0/24"]
    data = RoutingData()
    data.add_route(r1.id, "192.168.30.0/24", "192.168.20.2")
    entries = build_entries(topo, data, r1)
    assert [e.kind for e in entries] == ["Connectée", "Connectée", "Statique"]
    static = entries[-1]
    assert static.out_interface == "GigabitEthernet0/1"
    assert static.level == "ok" and static.status == "OK"


def test_entry_next_hop_outside_connected_warns():
    topo, r1, _r2 = _two_routers()
    data = RoutingData()
    data.add_route(r1.id, "192.168.30.0/24", "10.9.9.9")
    entries = build_entries(topo, data, r1)
    static = entries[-1]
    assert static.level == "warn"
    assert "hors des réseaux connectés" in static.status
    assert static.out_interface is None


def test_entry_overlapping_connected_warns():
    topo, r1, _r2 = _two_routers()
    data = RoutingData()
    data.add_route(r1.id, "192.168.10.128/25", "192.168.10.254")
    entries = build_entries(topo, data, r1)
    static = entries[-1]
    assert "Recouvre le réseau connecté 192.168.10.0/24" in static.status


def test_entry_duplicate_destination_is_error():
    topo, r1, _r2 = _two_routers()
    data = RoutingData(
        routes=[
            StaticRoute(r1.id, "192.168.30.0/24", "192.168.20.2"),
            StaticRoute(r1.id, "192.168.30.0/24", "192.168.20.2"),
        ]
    )
    entries = build_entries(topo, data, r1)
    assert entries[-1].level == "error"
    assert "déjà présente" in entries[-1].status


# -- joignabilité ------------------------------------------------------------------


def test_reachability_static_then_default():
    topo, r1, r2 = _two_routers()
    data = RoutingData()
    reach = reachability(topo, data)
    assert reach[r1.id]["192.168.30.0/24"] == "Non joignable"
    assert reach[r1.id]["192.168.10.0/24"] == "Connectée"

    data.add_route(r1.id, "192.168.30.0/24", "192.168.20.2")
    reach = reachability(topo, data)
    assert reach[r1.id]["192.168.30.0/24"] == "Statique via 192.168.20.2"
    # R2 ne sait toujours pas revenir vers .10
    assert reach[r2.id]["192.168.10.0/24"] == "Non joignable"

    data.add_route(r2.id, "0.0.0.0/0", "192.168.20.1")
    reach = reachability(topo, data)
    assert reach[r2.id]["192.168.10.0/24"] == "Par défaut via 192.168.20.1"


def test_reachability_cycle_does_not_loop():
    topo, r1, r2 = _two_routers()
    data = RoutingData()
    data.add_route(r1.id, "10.0.0.0/8", "192.168.20.2")
    data.add_route(r2.id, "10.0.0.0/8", "192.168.20.1")
    reach = reachability(topo, data)
    assert reach[r1.id]["192.168.10.0/24"] == "Connectée"


# -- Cisco ----------------------------------------------------------------------------


def test_router_config_content():
    topo, r1, _r2 = _two_routers()
    r1.interfaces[0].vlan_id = 10
    data = RoutingData()
    data.add_route(r1.id, "192.168.30.0/24", "192.168.20.2")
    data.add_route(r1.id, "0.0.0.0/0", "192.168.20.2")
    text = router_config(topo, data, r1)
    assert "hostname R1" in text
    assert "interface GigabitEthernet0/0.10" in text
    assert "encapsulation dot1Q 10" in text
    assert "ip address 192.168.10.1 255.255.255.0" in text
    assert "interface GigabitEthernet0/1" in text
    assert "ip route 192.168.30.0 255.255.255.0 192.168.20.2" in text
    assert "ip route 0.0.0.0 0.0.0.0 192.168.20.2" in text
    combined = all_configs(topo, data)
    assert "! ===== R1 =====" in combined and "! ===== R2 =====" in combined


# -- persistance -------------------------------------------------------------------------


def test_repository_routing_autonomous_and_project(tmp_path):
    from ipaddress import IPv4Network

    conn = connect(tmp_path / "rout.db")
    repo = ProjectRepository(conn)
    data = RoutingData()
    data.add_route(1, "192.168.30.0/24", "192.168.20.2")
    repo.save_routing(None, data.to_dict())
    assert repo.load_routing(None)["routes"][0]["destination"] == "192.168.30.0/24"

    project = NetworkProject(
        name="Site A",
        network=IPv4Network("192.168.10.0/24"),
        buildings=(Building("B1"),),
        departments=(Department("Compta", 10, building="B1"),),
    )
    project_id = repo.save(project)
    assert repo.adopt_routing(project_id)
    assert repo.load_routing(None) is None
    assert repo.load_routing(project_id)["routes"][0]["next_hop"] == "192.168.20.2"
    conn.close()
