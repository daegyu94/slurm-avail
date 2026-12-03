"""Read-only presentation of scheduler reservations."""

from __future__ import annotations

import time
from datetime import datetime

from .constants import Line
from .i18n import translate as tr
from .models import Cluster, ReservationInterval
from .text import line, plain


def upcoming_reservations(cluster: Cluster, now: float) -> list[ReservationInterval]:
    return sorted(
        (reservation for reservation in cluster.reservations if reservation.end > now),
        key=lambda reservation: (reservation.start, reservation.end, reservation.name),
    )


def reservation_time(timestamp: float, format_string: str = "%Y-%m-%d %H:%M %Z") -> str:
    return datetime.fromtimestamp(timestamp).astimezone().strftime(format_string)


def principals(reservation: ReservationInterval) -> list[tuple[str, str]]:
    return [
        (tr(label), value)
        for label, value in (
            ("Users", reservation.users),
            ("Accounts", reservation.accounts),
            ("Groups", reservation.groups),
        )
        if value not in ("", "(null)", "N/A")
    ]


def node_reservation_lines(cluster: Cluster, node_name: str) -> list[Line]:
    if cluster.reservations_error:
        return [
            plain(
                tr(
                    "Reservation data unavailable: {detail}",
                    detail=cluster.reservations_error,
                )
            )
        ]
    rows = []
    now = time.time()
    for reservation in upcoming_reservations(cluster, now):
        if node_name not in reservation.nodes and reservation.node_expression != "ALL":
            continue
        state = tr("ACTIVE" if reservation.start <= now else "UPCOMING")
        rows.append(
            line(
                (f"{reservation.name} · {state}", "reserved"),
            )
        )
        rows.append(
            plain(
                f"{tr('Ends')}  {reservation_time(reservation.end, '%m-%d %H:%M %Z')}"
            )
        )
        for label, value in principals(reservation):
            rows.append(plain(f"{label}  {value}"))
    return [line((tr("RESERVATIONS"), "title")), *rows] if rows else []


def print_reservations(clusters: list[Cluster]) -> int:
    now = time.time()
    failed = False
    for index, cluster in enumerate(clusters):
        if index:
            print()
        print(f"{tr('RESERVATIONS')} · {cluster.name}")
        error = cluster.error or cluster.reservations_error
        if error:
            print(tr("Reservation data unavailable: {detail}", detail=error))
            failed = True
            continue
        reservations = upcoming_reservations(cluster, now)
        if not reservations:
            print(tr("No active or upcoming reservations."))
        for reservation in reservations:
            state = tr("ACTIVE" if reservation.start <= now else "UPCOMING")
            nodes = reservation.node_expression or ", ".join(reservation.nodes) or "—"
            print(f"  {reservation.name} · {state}")
            for label, value in (
                (tr("Starts"), reservation_time(reservation.start)),
                (tr("Ends"), reservation_time(reservation.end)),
                (tr("Target nodes"), nodes),
                *principals(reservation),
                (tr("Resources"), reservation.resources.replace("(null)", "") or "—"),
            ):
                print(f"    {label}  {value}")
    return int(failed)
