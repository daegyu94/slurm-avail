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


def node(state: str = "IDLE", owner: str = "", alloc: int = 0) -> dict:
    return {
        "state": state,
        "reason": "disk check",
        "owner": owner,
        "cpu_alloc": alloc,
        "cpu_total": 4,
    }


def job(user: str, name: str, where: str, exclusive: bool = False) -> dict:
    return {
        "user": user,
        "name": name,
        "nodes": [where],
        "exclusive": exclusive,
        "end": "E",
    }


def test_verdict_separates_locked_shared_mine_and_free() -> None:
    nodes = {
        "lock": node("ALLOCATED", owner="alice", alloc=1),
        "resv": node("RESERVED"),
        "drain": node("IDLE+DRAIN"),
        "share": node("MIXED", alloc=1),
        "full": node("ALLOCATED", alloc=4),
        "mine": node("MIXED", alloc=1),
        "free": node(),
    }
    reservations = [
        {
            "name": "bench",
            "nodes": ["resv"],
            "users": ["alice"],
            "accounts": "(null)",
            "end": "E",
        }
    ]
    jobs = [
        job("alice", "exp", "lock", exclusive=True),
        job("alice", "dev", "share"),
        job("alice", "big", "full"),
        job("bob", "work", "mine"),
    ]

    def verdict(user: str, name: str) -> tuple[str, list[str]]:
        return gate.verdict(user, name, nodes, reservations, jobs)

    assert verdict("bob", "lock") == ("blocked", ["잠금   alice exp, E까지"])
    assert verdict("alice", "lock") == ("mine", ["내 잠금   exp, E까지"])
    assert verdict("bob", "resv") == ("blocked", ["예약   alice bench, E까지"])
    assert verdict("alice", "resv") == ("mine", ["내 예약   bench, E까지"])
    assert verdict("bob", "drain") == ("blocked", ["점검   disk check"])
    assert verdict("bob", "share") == ("shared", ["alice dev, E까지", "CPU 3/4 여유"])
    assert verdict("bob", "full")[0] == "blocked"
    assert verdict("bob", "mine") == ("mine", ["내 사용   work, E까지"])
    jobs.append(job("bob", "dev2", "share"))
    assert verdict("bob", "share") == (
        "mine",
        ["내 사용   dev2, E까지", "함께 사용   alice dev, E까지"],
    )
    assert verdict("bob", "free") == ("free", [])


def test_box_pads_korean_by_terminal_cells() -> None:
    lines = gate.box(
        [("한글 abc", ""), None, ("x" * 200, "")], "제목", colored=False
    ).splitlines()
    assert {gate.cells(line) for line in lines} == {gate.BOX_WIDTH}
    assert gate.by_prefix(["gpu02", "gpu04", "stor02"]) == ["gpu02 gpu04", "stor02"]


def test_reason_stops_at_next_slurm_field_and_drops_stamp() -> None:
    line = "NodeName=stor08 State=IDLE+DRAIN Reason=ecc count=5 [root@now] Comment=x"
    assert gate.reason_of(line) == "ecc count=5"


def test_folded_views_compact_names_and_pin_lines(monkeypatch, capsys) -> None:
    assert (
        gate.compact(["gpu02", "stor02", "stor03", "stor04", "stor07"])
        == "gpu02 stor02~04 stor07"
    )
    footer = gate.box([("a", "")], "t", colored=False, footer="펼치기").splitlines()[-1]
    assert footer.startswith("+-- 펼치기 ") and gate.cells(footer) == gate.BOX_WIDTH
    data = {
        "time": "06:46",
        "blocked": ["gpu03"],
        "shared": [],
        "mine": [],
        "free": ["gpu02"],
    }
    monkeypatch.setattr(gate, "summary", lambda user: data)
    gate.pin("bob", 0, 90)
    assert gate.cells(capsys.readouterr().out) == 90
    gate.pin("bob", 1, 90)
    assert "gpu03" in capsys.readouterr().out
    gate.line("bob")
    assert capsys.readouterr().out == "X1 ~0 *0 free1"
