from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path

_path = Path(__file__).parents[1] / "gateway" / "cluster-gate"
_loader = SourceFileLoader("cluster_gate", str(_path))
gate = importlib.util.module_from_spec(
    importlib.util.spec_from_loader("cluster_gate", _loader)
)
_loader.exec_module(gate)


def test_warns_only_about_other_users_and_maintenance() -> None:
    nodes = {
        "gpu01": {"state": "ALLOCATED", "reason": ""},
        "gpu03": {"state": "RESERVED", "reason": ""},
        "stor01": {"state": "ALLOCATED", "reason": ""},
        "stor08": {"state": "IDLE+DRAIN", "reason": "disk check"},
        "gpu02": {"state": "IDLE", "reason": ""},
    }
    reservations = [
        {
            "name": "bench",
            "nodes": ["gpu03"],
            "users": ["alice"],
            "accounts": "(null)",
            "end": "E",
        }
    ]
    jobs = [
        {"user": "alice", "name": "train", "nodes": ["gpu01"]},
        {"user": "bob", "name": "io", "nodes": ["stor01"]},
    ]

    def notes(user: str, node: str) -> tuple[list[str], list[str]]:
        return gate.node_notes(user, node, nodes, reservations, jobs)

    assert notes("bob", "gpu03")[0] == ["alice의 실험 예약 bench (E까지)"]
    assert notes("alice", "gpu03") == ([], ["내 실험 예약 bench (E까지)"])
    assert notes("bob", "gpu01")[0] == ["alice의 작업 train 실행 중"]
    assert notes("bob", "stor01") == ([], ["내 작업 io 실행 중"])
    assert notes("bob", "stor08")[0] == [
        "점검 또는 사용 불가 상태 IDLE+DRAIN (disk check)"
    ]
    assert notes("bob", "gpu02") == ([], [])


def test_reason_stops_at_next_slurm_field() -> None:
    line = "NodeName=stor08 State=IDLE+DRAIN Reason=ecc count=5 [root@now] Comment=x"
    assert gate.reason_of(line) == "ecc count=5 [root@now]"
