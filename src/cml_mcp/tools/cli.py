# Copyright (c) 2025-2026  Cisco Systems, Inc.
# All rights reserved.

# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions
# are met:
# 1. Redistributions of source code must retain the above copyright
#    notice, this list of conditions and the following disclaimer.
# 2. Redistributions in binary form must reproduce the above copyright
#    notice, this list of conditions and the following disclaimer in the
#    documentation and/or other materials provided with the distribution.

# THIS SOFTWARE IS PROVIDED BY THE AUTHOR AND CONTRIBUTORS ``AS IS'' AND
# ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
# ARE DISCLAIMED.  IN NO EVENT SHALL THE AUTHOR OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS
# OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION)
# HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT
# LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY
# OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF
# SUCH DAMAGE.

"""
CLI command and console log tools for CML MCP server.
"""

import logging
import re

import httpx2
from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError

from cml_mcp.cml.simple_webserver.schemas.common import UUID4Type
from cml_mcp.cml.simple_webserver.schemas.nodes import NodeLabel
from cml_mcp.tools.dependencies import get_cml_client_dep
from cml_mcp.tools.errors import sanitize_http_error
from cml_mcp.types import ConsoleLogOutput

logger = logging.getLogger("cml-mcp.tools.cli")


async def _send_cli_command_native(
    client,
    lab_id: UUID4Type,
    label: str,
    commands: str,
    config_command: bool,
    console: int,
    username: str | None = None,
    password: str | None = None,
    enable_password: str | None = None,
) -> str:
    """
    Send CLI via POST /labs/{lab_id}/nodes/{node_id}/cli (CML 2.11+).

    Needs only a bearer token, so it works with API-token (CML_JWT) auth. The whole *commands* string is one Unicon session so
    config-mode blocks keep context. Blank lines are dropped. Credentials given here apply to this request only, are never
    logged and are redacted from the returned output.
    """
    command = "\n".join(line for line in commands.splitlines() if line.strip())
    if not command:
        raise ToolError("No CLI command was provided")
    nodes = await client.get(f"/labs/{lab_id}/nodes", params={"data": True, "operational": False})
    node_id = next((n["id"] for n in nodes if n["label"] == label), None)
    if node_id is None:
        raise ToolError(f"No node with label '{label}' was found in lab {lab_id}")
    credentials = {
        key: value
        for key, value in {
            "username": username,
            "password": password,
            "enable_password": enable_password,
        }.items()
        if value is not None
    }
    payload = {
        "config_command": config_command,
        "command": command,
        "serial_port": console,
        "timeout": 300,
        **credentials,
    }
    try:
        output = await client.post(
            f"/labs/{lab_id}/nodes/{node_id}/cli",
            data=payload,
            timeout=310,  # Slightly above the server-side max CLI timeout (300s).
        )
    except httpx2.HTTPStatusError as e:
        if e.response.status_code == 404:  # The node was just resolved, so the route itself is missing (CML < 2.11).
            raise ToolError("This CML server has no /cli API (added in CML 2.11). CLI commands need a CML 2.11 or newer controller.") from e
        # 2.11.0 rejects unknown credential keys (extra=forbid). Do not log the body: it can echo secrets.
        if credentials and e.response.status_code in (400, 422):
            raise ToolError("Request-only CLI credentials require CML 2.11.1 or newer.") from None
        if credentials:
            logger.warning("Upstream CML HTTP error %s", e.response.status_code)
            raise ToolError("CLI request failed") from None
        raise sanitize_http_error(e) from None
    except Exception:
        logger.error("CLI request failed")
        raise ToolError("CLI request failed") from None
    for secret in sorted({v for v in credentials.values() if v}, key=len, reverse=True):
        output = output.replace(secret, "<redacted>")
    return output


async def _run_cli(
    ctx: Context,
    lab_id: UUID4Type,
    label: str,
    commands: str,
    config_command: bool,
    console: int,
    username: str | None = None,
    password: str | None = None,
    enable_password: str | None = None,
) -> str:
    """Shared body of send_cli_command / send_cli_config_command."""
    client = get_cml_client_dep()
    try:
        return await _send_cli_command_native(
            client, lab_id, str(label), commands, config_command, console, username, password, enable_password
        )
    except ToolError:
        raise
    except Exception:
        # Not the exception itself: it can carry request credentials.
        logger.error("Error sending CLI command to node %s in lab %s", label, lab_id)
        raise ToolError("CLI request failed") from None


def register_tools(mcp: FastMCP) -> None:
    """Register all CLI and console tools with the FastMCP server."""

    @mcp.tool(
        annotations={"title": "Get Console Logs for a CML Node", "readOnlyHint": True},
    )
    async def get_console_log(
        lab_id: UUID4Type,
        node_id: UUID4Type,
        console: int = 0,
    ) -> list[ConsoleLogOutput]:
        """
        Get the console output history for a node by lab and node UUID. The node must be started.

        Returns log entries (time in ms since start + message) from the selected serial console
        (default 0). Some nodes (e.g. Docker-based) expose multiple consoles -- use console=1 for
        the second port. Useful for boot troubleshooting and verifying CLI command results.

        Examples:
        - "Show me the console output for router R1"
        - "Get the boot log for the firewall node"
        - "Tail the second console (console 1) on the Alpine container"
        """

        client = get_cml_client_dep()
        return_lines = []
        try:
            resp = await client.get(f"/labs/{lab_id}/nodes/{node_id}/consoles/{console}/log")
        except httpx2.HTTPStatusError as e:
            if e.response.status_code == 400:
                raise ToolError(f"Console index {console} does not exist for node {node_id}") from e
            raise sanitize_http_error(e) from e
        except Exception as e:
            logger.exception("Error getting console log for node %s in lab %s", node_id, lab_id)
            raise ToolError(e) from e
        lines = re.split(r"\r?\n", resp)
        for line in lines:
            if not line.startswith("|"):
                if len(return_lines) > 0:
                    # Append to the last message if the line does not start with a timestamp
                    return_lines[-1].message += "\n" + line
                continue
            _, log_time, msg = line.split("|", 2)
            return_lines.append(ConsoleLogOutput(time=int(log_time), message=msg))
        return return_lines

    @mcp.tool(
        annotations={"title": "Send Exec CLI Command to CML Node", "readOnlyHint": False, "destructiveHint": False},
    )
    async def send_cli_command(
        lab_id: UUID4Type,
        label: NodeLabel,  # pyright: ignore[reportInvalidTypeForm]
        commands: str,
        ctx: Context,
        console: int = 0,
        username: str | None = None,
        password: str | None = None,
        enable_password: str | None = None,
    ) -> str:
        """
        Send exec/operational-mode CLI commands to a running node via the CML /cli API, or the
        CML 2.11+ /cli API when using API-token auth (e.g. "show version", "ping", "traceroute").
        Identify the node by lab UUID and node label (NOT node UUID). Node must be in BOOTED state. Returns command output text.

        - Separate multiple commands with newlines.
        - Does NOT enter configuration mode -- to change device configuration, use
          send_cli_config_command instead.
        - Optional console: pick a non-default serial console (e.g. console=1 for some Docker nodes).
        - Optional username/password/enable_password: request-only credentials (CML 2.11.1+). Omitted fields use the
          stored credentials; password also overrides enable_password unless that is given. Never saved to the node or lab.

        Note: most exec commands are read-only (show/ping/traceroute), but a few (e.g. "reload",
        "clear counters", "debug ...") still change device state -- review unfamiliar commands
        before running them.

        Examples:
        - "Run 'show ip route' on router R1 in lab abc123"
        - "Ping 10.0.0.1 from node R1"
        - "Show the running config of the firewall"
        """

        return await _run_cli(ctx, lab_id, label, commands, False, console, username, password, enable_password)

    @mcp.tool(
        annotations={"title": "Send Configuration CLI Command to CML Node", "readOnlyHint": False, "destructiveHint": True},
    )
    async def send_cli_config_command(
        lab_id: UUID4Type,
        label: NodeLabel,  # pyright: ignore[reportInvalidTypeForm]
        commands: str,
        ctx: Context,
        console: int = 0,
        username: str | None = None,
        password: str | None = None,
        enable_password: str | None = None,
    ) -> str:
        """
        Send configuration-mode CLI commands to a running node via the CML /cli API. Identify the
        node by lab UUID and node label (NOT node UUID). Node must be in BOOTED state. Returns
        command output text.

        - Separate multiple commands with newlines.
        - Enters configuration mode automatically -- DO NOT include "configure terminal" or "end".
        - Optional console: pick a non-default serial console (e.g. console=1 for some Docker nodes).
        - Optional username/password/enable_password: request-only credentials (CML 2.11.1+). Omitted fields use the
          stored credentials; password also overrides enable_password unless that is given. Never saved to the node or lab.

        CRITICAL: Modifies device configuration. Review commands carefully before executing, and
        confirm with the user before running.

        Examples:
        - "Configure interface Gi0/1 with IP 10.0.0.1/24 on R1"
        - "Add a static route on R1 pointing to 0.0.0.0/0 via 10.0.0.1"
        - "Set the hostname of the firewall to EDGE-FW1"
        """
        return await _run_cli(ctx, lab_id, label, commands, True, console, username, password, enable_password)
