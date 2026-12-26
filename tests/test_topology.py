"""Tests du modèle de topologie et de sa persistance SQLite."""

import pytest

from database.connection import connect
from database.repositories import ProjectRepository
from models.department import Department
from models.project import Building, NetworkProject
from models.topology import (
    DeviceKind,
    Interface,
    Topology,
    interface_name,
    parse_interface_ip,
)


# -- modèle ---------------------------------------------------------------------


def test_add_device_defaults():
    topo = Topology()
    router = topo.add_device(DeviceKind.ROUTER)
    switch = topo.add_device(DeviceKind.SWITCH)
    server = topo.add_device(DeviceKind.SERVER)
    client = topo.add_device(DeviceKind.CLIENT)
    assert (router.name, switch.name, server.name, client.name) == (
        "Routeur",
        "Switch",
        "Serveur",
        "Client",
    )
    assert [i.name for i in router.interfaces] == [
        "GigabitEthernet0/0",
        "GigabitEthernet0/1",
    ]
    assert [i.name for i in server.interfaces] == ["Ethernet0"]
    assert [d.id for d in topo.devices] == [1, 2, 3, 4]


def test_add_device_unique_names():
    topo = Topology()
    topo.add_device(DeviceKind.SWITCH)
    second = topo.add_device(DeviceKind.SWITCH)
    assert second.name == "Switch 2"
    with pytest.raises(ValueError):
        topo.rename_device(second.id, "switch")
    topo.rename_device(second.id, "SW-Acces")
    assert topo.device(second.id).name == "SW-Acces"


def test_connect_and_disconnect_symmetry():
    topo = Topology()
    a = topo.add_device(DeviceKind.ROUTER)
    b = topo.add_device(DeviceKind.SWITCH)
    topo.connect(a.id, "GigabitEthernet0/0", b.id, "GigabitEthernet0/0")
    assert a.interfaces[0].linked and b.interfaces[0].linked
    assert len(topo.links()) == 1
    with pytest.raises(ValueError):
        topo.connect(a.id, "GigabitEthernet0/0", b.id, "GigabitEthernet0/1")
    assert topo.disconnect(a.id, "GigabitEthernet0/0")
    assert not a.interfaces[0].linked and not b.interfaces[0].linked
    assert topo.links() == []


def test_remove_device_disconnects_peers():
    topo = Topology()
    a = topo.add_device(DeviceKind.ROUTER)
    b = topo.add_device(DeviceKind.CLIENT)
    topo.connect(a.id, "GigabitEthernet0/0", b.id, "Ethernet0")
    assert topo.remove_device(b.id)
    assert not a.interfaces[0].linked
    assert topo.device(b.id) is None


def test_interface_ip_and_vlan_validation():
    assert parse_interface_ip("192.168.10.1") == "192.168.10.1/32"
    assert parse_interface_ip(" 192.168.10.1/24 ") == "192.168.10.1/24"
    with pytest.raises(ValueError):
        parse_interface_ip("192.168.10.999/24")
    with pytest.raises(ValueError):
        Interface("Ethernet0", vlan_id=5000)
    iface = Interface("Ethernet0", vlan_id=10, ip="192.168.10.5/25")
    assert iface.ip == "192.168.10.5/25"


def test_interface_for_link_creates_when_all_busy():
    topo = Topology()
    a = topo.add_device(DeviceKind.CLIENT)
    b = topo.add_device(DeviceKind.SWITCH)
    topo.connect(a.id, "Ethernet0", b.id, "GigabitEthernet0/0")
    extra = topo.interface_for_link(a.id)
    assert extra.name == "Ethernet1"


def test_add_and_remove_interface():
    topo = Topology()
    a = topo.add_device(DeviceKind.ROUTER)
    added = topo.add_interface(a.id)
    assert added.name == "GigabitEthernet0/2"
    assert topo.remove_interface(a.id, "GigabitEthernet0/2")
    assert a.interface("GigabitEthernet0/2") is None


def test_interface_name():
    assert interface_name(DeviceKind.ROUTER, 1) == "GigabitEthernet0/0"
    assert interface_name(DeviceKind.SWITCH, 3) == "GigabitEthernet0/2"
    assert interface_name(DeviceKind.SERVER, 2) == "Ethernet1"


def test_topology_serialization_roundtrip():
    topo = Topology()
    a = topo.add_device(DeviceKind.ROUTER, 12, 34)
    b = topo.add_device(DeviceKind.SWITCH, -5, 7)
    topo.connect(a.id, "GigabitEthernet0/0", b.id, "GigabitEthernet0/0")
    a.interfaces[0].vlan_id = 10
    a.interfaces[0].ip = "192.168.10.1/25"
    restored = Topology.from_dict(topo.to_dict())
    assert [d.name for d in restored.devices] == ["Routeur", "Switch"]
    ra = restored.device(a.id)
    assert (ra.x, ra.y) == (12.0, 34.0)
    assert ra.interfaces[0].vlan_id == 10
    assert ra.interfaces[0].ip == "192.168.10.1/25"
    assert ra.interfaces[0].linked
    assert restored.add_device(DeviceKind.CLIENT).id == 3


def test_from_dict_drops_orphan_links():
    data = {
        "next_id": 3,
        "devices": [
            {
                "id": 1,
                "name": "Routeur",
                "kind": "Routeur",
                "x": 0,
                "y": 0,
                "interfaces": [
                    {
                        "name": "GigabitEthernet0/0",
                        "vlan_id": None,
                        "ip": None,
                        "peer_device_id": 99,
                        "peer_interface": "Ethernet0",
                    }
                ],
            }
        ],
    }
    restored = Topology.from_dict(data)
    assert not restored.devices[0].interfaces[0].linked


# -- persistance ------------------------------------------------------------------


def test_repository_topology_autonomous_and_project(tmp_path):
    conn = connect(tmp_path / "topo.db")
    repo = ProjectRepository(conn)
    topo = Topology()
    router = topo.add_device(DeviceKind.ROUTER)
    topo.rename_device(router.id, "R1")
    repo.save_topology(None, topo.to_dict())
    loaded = repo.load_topology(None)
    assert loaded["devices"][0]["name"] == "R1"

    from ipaddress import IPv4Network

    project = NetworkProject(
        name="Site A",
        network=IPv4Network("192.168.10.0/24"),
        buildings=(Building("B1"),),
        departments=(Department("Compta", 10, building="B1"),),
    )
    project_id = repo.save(project)
    assert repo.adopt_topology(project_id)
    assert repo.load_topology(None) is None
    assert repo.load_topology(project_id)["devices"][0]["name"] == "R1"
    conn.close()


def test_repository_topology_replaces(tmp_path):
    conn = connect(tmp_path / "topo.db")
    repo = ProjectRepository(conn)
    repo.save_topology(None, Topology().to_dict())
    assert repo.load_topology(None) == {"next_id": 1, "devices": []}
    topo = Topology()
    topo.add_device(DeviceKind.CLIENT)
    repo.save_topology(None, topo.to_dict())
    assert len(repo.load_topology(None)["devices"]) == 1
    conn.close()
