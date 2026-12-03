from __future__ import annotations

import sys
from pathlib import Path

from slurm_avail import cli
from slurm_avail.collect import parse_nodes, parse_schedule
from slurm_avail.i18n import translate, use_language
from slurm_avail.models import Cluster, ReservationInterval
from slurm_avail.node_views import (
    architecture_nodes,
    cluster_architectures,
    cluster_body_layout,
    node_detail_lines,
)
from slurm_avail.reservation_views import print_reservations
from slurm_avail.text import clipped_line, padded_cells, slice_cells, visible_length


def test_korean_cells_keep_table_boundaries() -> None:
    assert slice_cells("노드X", 1, 4) == " 드"
    assert padded_cells("노드", 6) == "노드  "
    spans = [("노드", "title"), (" 12", "normal")]
    assert visible_length(spans) == 7
    assert clipped_line(spans, 3) == [("노 ", "title")]


def test_korean_cli_config_and_english_default(monkeypatch, capsys, tmp_path) -> None:
    common = [
        "slurm-avail",
        "--once",
        "--init",
        "--config",
        str(tmp_path / "none.toml"),
    ]
    monkeypatch.setattr(sys, "argv", [*common, "--lang", "ko"])
    assert cli.main() == 0
    korean = capsys.readouterr().out
    assert "[노드]" in korean
    assert "대시보드 설정" in korean
    assert "노드 갱신 간격" in korean

    monkeypatch.setattr(sys, "argv", common)
    assert cli.main() == 0
    assert "DASHBOARD CONFIGURATION" in capsys.readouterr().out


def test_reservation_parser_preserves_access_metadata_and_failures() -> None:
    def schedule(raw: str) -> str:
        return (
            "__TIMEZONE__|+0000\n__RESERVATIONS__\n"
            f"{raw}\n"
            "__RUNNING_JOBS__\n__USER_JOBS__\n__PENDING_PRIORITIES__\n"
            "__PRIORITIES__\n__FAIRSHARE__\n__PRIORITY_CONFIG__\n"
        )

    parsed = parse_schedule(
        schedule(
            "ReservationName=experiment StartTime=2030-08-18T12:00:00 "
            "EndTime=2030-08-18T14:00:00 Nodes=gpu[01-02] "
            "Users=alice Accounts=research Groups=lab TRES=cpu=4"
        ),
        "alice",
    )
    reservation = parsed.reservations[0]
    assert reservation.nodes == ("gpu01", "gpu02")
    assert reservation.node_expression == "gpu[01-02]"
    assert (reservation.users, reservation.accounts, reservation.groups) == (
        "alice",
        "research",
        "lab",
    )
    assert reservation.resources == "cpu=4"
    errored = parse_schedule(schedule("__ERROR__|Access denied"), "alice")
    assert errored.reservations_error == "Access denied"
    assert errored.reservations == []


def test_reservation_cli_selects_cluster_and_prints_recipients(
    monkeypatch, capsys, tmp_path: Path
) -> None:
    config = tmp_path / "config.toml"
    config.write_text(
        'version = 1\n[[clusters]]\nname = "A"\nmode = "local"\n'
        '[[clusters]]\nname = "B"\nmode = "local"\n'
    )

    def fetch(config, *_args, **kwargs):
        assert [cluster.name for cluster in config.clusters] == ["B"]
        assert kwargs["include_schedule"]
        return [
            Cluster(
                "B",
                "local",
                reservations=[
                    ReservationInterval(
                        "experiment", 1, 4_000_000_000, ("gpu03",), users="alice"
                    )
                ],
            )
        ]

    monkeypatch.setattr(cli, "fetch_all_clusters", fetch)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "slurm-avail",
            "--lang",
            "ko",
            "--reservations",
            "--cluster",
            "B",
            "--config",
            str(config),
        ],
    )
    assert cli.main() == 0
    output = capsys.readouterr().out
    assert "실험 예약 · B" in output
    assert "experiment · 진행 중" in output
    assert "대상 노드  gpu03" in output
    assert "사용자  alice" in output
    assert "종료" in output


def test_reservation_command_failure_is_distinct_from_no_reservations(capsys) -> None:
    with use_language("ko"):
        assert (
            print_reservations(
                [
                    Cluster("unavailable", "local", reservations_error="Access denied"),
                    Cluster("empty", "local"),
                ]
            )
            == 1
        )
        assert translate("NODES") == "노드"
    output = capsys.readouterr().out
    assert "예약을 조회할 수 없습니다 · Access denied" in output
    assert "현재 진행 중이거나 예정된 예약이 없습니다." in output
    assert translate("NODES") == "NODES"


def test_open_group_allows_inspecting_reserved_and_drained_nodes() -> None:
    nodes = parse_nodes(
        "NodeName=gpu03 CPUTot=4 RealMemory=8192 State=RESERVED\n"
        "NodeName=gpu04 CPUTot=4 RealMemory=8192 State=IDLE+DRAIN "
        "Reason=Checking the disk [root@now] CfgTRES=cpu=4",
        "alice",
    )
    cluster = Cluster(
        "demo",
        "local",
        nodes=nodes,
        reservations=[
            ReservationInterval(
                "experiment", 1, 4_000_000_000, ("gpu03",), users="alice"
            )
        ],
    )
    architecture = cluster_architectures(cluster)[0]
    assert not architecture_nodes(cluster, architecture)
    assert {
        node.name
        for node in architecture_nodes(cluster, architecture, include_unavailable=True)
    } == {"gpu03", "gpu04"}
    _, positions, _, _ = cluster_body_layout(
        cluster, colored=True, open_architecture=architecture
    )
    assert set(positions) == {"gpu03", "gpu04"}
    details = {
        node.name: " ".join(
            text for row in node_detail_lines(cluster, node) for text, _style in row
        )
        for node in nodes
    }
    assert "experiment" in details["gpu03"] and "alice" in details["gpu03"]
    assert "Checking the disk" in details["gpu04"]


def test_reason_keeps_lowercase_key_value_text_and_null_tres_is_blank(capsys) -> None:
    nodes = parse_nodes(
        "NodeName=stor08 CPUTot=4 RealMemory=8192 State=IDLE+DRAIN "
        "Reason=ecc errors count=5 [root@now] CfgTRES=cpu=4",
        "alice",
    )
    assert nodes[0].reason == "ecc errors count=5 [root@now]"
    print_reservations(
        [
            Cluster(
                "demo",
                "local",
                reservations=[
                    ReservationInterval(
                        "maint", 1, 4_000_000_000, (), resources="(null)"
                    )
                ],
            )
        ]
    )
    assert "(null)" not in capsys.readouterr().out
