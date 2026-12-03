# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==2.3.0"]
# ///

"""Expose slurm-avail snapshots as a read-only MCP tool."""

from __future__ import annotations

import os
import subprocess
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

mcp = MCPServer("slurm-avail")


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def cluster_status(
    view: Literal["nodes", "jobs", "reservations"] = "nodes",
    cluster: str | None = None,
    language: Literal["en", "ko"] = "ko",
) -> str:
    """Read Slurm node, job or reservation status.

    Set cluster to a configured name to limit the snapshot to that cluster.
    """
    command = [os.environ.get("SLURM_AVAIL_BIN", "slurm-avail"), f"--lang={language}"]
    if view == "reservations":
        command.append("--reservations")
    else:
        command.extend(["--once", f"--view={view}"])
    if cluster:
        command.append(f"--cluster={cluster}")
    config = os.environ.get("SLURM_AVAIL_CONFIG")
    if config:
        command.append(f"--config={config}")
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=90,
            stdin=subprocess.DEVNULL,
        )
    except FileNotFoundError as error:
        raise ToolError(
            "slurm-avail executable not found; set SLURM_AVAIL_BIN."
        ) from error
    except subprocess.TimeoutExpired as error:
        raise ToolError("Slurm snapshot timed out.") from error
    output, errors = result.stdout.strip(), result.stderr.strip()
    if result.returncode and not output:
        raise ToolError(errors or "slurm-avail failed.")
    # Partial results: keep healthy clusters' output and append the failure.
    return f"{output}\n\n{errors}".strip() if result.returncode else output


if __name__ == "__main__":
    mcp.run(transport="stdio")
