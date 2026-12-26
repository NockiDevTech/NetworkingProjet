"""Tests du format compact partageable (.ipa) : projet + schéma + routes."""

import gzip
import json

import pytest

from models.project import example_project
from models.routing import RoutingData
from models.topology import DeviceKind, Topology
from services.project_compact import (
    build_payload,
    load_compact_project,
    payload_from_dict,
    save_compact_project,
)
from services.project_json import save_project_json


def _sample_topology():
    topo = Topology()
    router = topo.add_device(DeviceKind.ROUTER)
    server = topo.add_device(DeviceKind.SERVER)
    topo.rename_device(router.id, "R1")
    topo.connect(router.id, "GigabitEthernet0/0", server.id, "Ethernet0")
    router_iface = topo.device(router.id).interfaces[0]
    router_iface.ip = "192.168.10.1/24"
    router_iface.vlan_id = 10
    return topo, router


def test_compact_roundtrip_complete(tmp_path):
    topo, router = _sample_topology()
    routing = RoutingData()
    routing.add_route(router.id, "192.168.30.0/24", "192.168.10.2")
    routing.add_route(router.id, "0.0.0.0/0", "192.168.10.254")
    project = example_project()

    path = tmp_path / "partage.ipa"
    save_compact_project(project, topo, routing, path)
    bundle = load_compact_project(path)

    assert bundle.project.name == project.name
    assert str(bundle.project.network) == str(project.network)
    assert len(bundle.project.departments) == len(project.departments)
    assert bundle.topology is not None
    assert [d.name for d in bundle.topology.devices] == ["R1", "Serveur"]
    assert len(bundle.topology.links()) == 1
    iface = bundle.topology.devices[0].interfaces[0]
    assert iface.ip == "192.168.10.1/24" and iface.vlan_id == 10
    assert bundle.routing is not None
    assert [(r.destination, r.next_hop) for r in bundle.routing.routes] == [
        ("192.168.30.0/24", "192.168.10.2"),
        ("0.0.0.0/0", "192.168.10.254"),
    ]


def test_compact_is_smaller_than_pretty_json(tmp_path):
    topo, router = _sample_topology()
    routing = RoutingData()
    routing.add_route(router.id, "192.168.30.0/24", "192.168.10.2")
    ipa = tmp_path / "p.ipa"
    save_compact_project(example_project(), topo, routing, ipa)
    pretty = tmp_path / "p.json"
    save_project_json(example_project(), pretty)
    payload_pretty = json.dumps(
        build_payload(example_project(), topo, routing), indent=2
    ).encode("utf-8")
    assert ipa.stat().st_size < pretty.stat().st_size
    assert ipa.stat().st_size < len(payload_pretty) // 2


def test_compact_project_only(tmp_path):
    path = tmp_path / "mini.ipa"
    save_compact_project(example_project(), None, None, path)
    bundle = load_compact_project(path)
    assert bundle.project.name == example_project().name
    assert bundle.topology is None
    assert bundle.routing.routes == []


def test_compact_plain_json_fallback(tmp_path):
    payload = build_payload(example_project())
    path = tmp_path / "clair.ipa"
    path.write_text(json.dumps(payload), encoding="utf-8")
    bundle = load_compact_project(path)
    assert bundle.project.name == example_project().name


def test_compact_rejects_garbage_and_wrong_format(tmp_path):
    bad = tmp_path / "bad.ipa"
    bad.write_bytes(b"ceci n'est pas un fichier ipa")
    with pytest.raises(ValueError):
        load_compact_project(bad)

    wrong = tmp_path / "wrong.ipa"
    wrong.write_bytes(gzip.compress(b'{"format": "autre", "version": 1}'))
    with pytest.raises(ValueError):
        load_compact_project(wrong)

    with pytest.raises(ValueError):
        payload_from_dict({"format": "ip-architect-compact", "version": 99})
