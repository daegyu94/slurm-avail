from __future__ import annotations

import importlib.util
import re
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
    jobs[2]["cpus"] = 4  # "big" holds every CPU of "full"

    def verdict(user: str, name: str) -> tuple[str, list[str]]:
        return gate.verdict(user, name, nodes, reservations, jobs)

    assert verdict("bob", "lock") == ("blocked", ["잠금   alice exp, E까지"])
    assert verdict("alice", "lock") == ("mine", ["내 잠금   exp, E까지"])
    assert verdict("bob", "resv") == ("blocked", ["예약   alice bench, E까지"])
    assert verdict("alice", "resv") == ("mine", ["내 예약   bench, E까지"])
    assert verdict("bob", "drain") == ("blocked", ["점검   disk check"])
    assert verdict("bob", "share") == ("shared", ["alice dev, E까지"])
    assert verdict("bob", "full")[0] == "blocked"  # a batch job holds every CPU
    jobs[2].update(name="node-use", oversubscribe=True)  # cnode use shares the node
    assert verdict("bob", "full")[0] == "shared"
    assert verdict("bob", "mine") == ("mine", ["내 작업   work, E까지"])
    jobs.append(job("bob", "dev2", "share"))
    assert verdict("bob", "share") == (
        "mine",
        ["내 작업   dev2, E까지", "함께 사용   alice dev, E까지"],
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
    for index in range(5):  # a closed frame as wide as the terminal
        gate.pin("bob", index, 200)
        line = re.sub(r"#\[[^]]*\]", "", capsys.readouterr().out)
        assert gate.cells(line) == 200 and line[0] in "|+" and line[-1] in "|+"
    gate.pin("bob", 1, 200)
    assert "gpu03" in capsys.readouterr().out
    gate.line("bob")
    assert capsys.readouterr().out == "X1 ~0 *0 free1"


def test_cluster_name_prefers_registered_local_cluster(monkeypatch, tmp_path) -> None:
    config = tmp_path / "slurm-avail" / "config.toml"
    config.parent.mkdir()
    config.write_text(
        '[[clusters]]\nname = "remote"\nmode = "ssh"\n\n'
        '[[clusters]]\nname = "GPU-A"\nmode = "local"\n'
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert gate.cluster_name() == "GPU-A"
    assert gate.heading("bob", "07:40", "GPU-A").startswith("GPU-A 클러스터 사용 현황")


def test_precheck_refuses_locked_and_shared_nodes(monkeypatch, capsys) -> None:
    nodes = {
        "lock": node("ALLOCATED", alloc=1),
        "share": node("MIXED", alloc=1),
        "mine": node("MIXED", alloc=1),
        "free": node(),
    }
    jobs = [
        job("alice", "node-lock", "lock", exclusive=True),
        job("alice", "node-use", "share"),
        job("bob", "node-lock", "mine", exclusive=True),
    ]
    monkeypatch.setattr(gate, "collect", lambda: (nodes, [], jobs))
    assert gate.precheck("bob", "lock", "use") == 1
    assert "[FAIL]" in capsys.readouterr().err
    assert gate.precheck("bob", "share", "lock") == 1
    assert gate.precheck("bob", "share", "use") == 0
    assert gate.precheck("bob", "mine", "lock") == 3  # already mine: [WARN]
    assert gate.precheck("bob", "free", "lock") == 0
    assert gate.precheck("bob", "nope", "lock") == 1


def test_folded_names_mark_my_nodes_shared_with_others() -> None:
    entries = [
        ("gpu01", ["내 사용   node-use", "함께 사용   alice dev"]),
        ("gpu02", []),
    ]
    assert gate.folded_names(entries) == ["gpu01(공유)", "gpu02"]
    assert gate.compact(gate.folded_names(entries)) == "gpu01(공유) gpu02"
