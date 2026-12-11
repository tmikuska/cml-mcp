# Copyright (c) 2025-2026  Cisco Systems, Inc.
# All rights reserved.

from unittest.mock import AsyncMock, MagicMock

import httpx2
import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError

from cml_mcp.tools.cli import _send_cli_command_native, register_tools

LAB_ID = "90f84e38-a71c-4d57-8d90-00fa8a197385"
NODE_ID = "11111111-1111-4111-8111-111111111111"


def _client() -> MagicMock:
    client = MagicMock()
    client.get = AsyncMock(return_value=[{"label": "R1", "id": NODE_ID}])
    client.post = AsyncMock(return_value="ok")
    return client


async def test_native_cli_posts_multiline_commands_once():
    client = _client()
    assert await _send_cli_command_native(client, LAB_ID, "R1", "interface Gi0/1\n\nno shutdown", True, 1) == "ok"
    client.post.assert_awaited_once_with(
        f"/labs/{LAB_ID}/nodes/{NODE_ID}/cli",
        data={"config_command": True, "command": "interface Gi0/1\nno shutdown", "serial_port": 1, "timeout": 300},
        timeout=310,
    )


@pytest.mark.parametrize("label,commands,match", [("R1", "\n \n", "No CLI command"), ("R2", "show version", "No node with label")])
async def test_native_cli_errors(label, commands, match):
    client = _client()
    with pytest.raises(ToolError, match=match):
        await _send_cli_command_native(client, LAB_ID, label, commands, False, 0)
    client.post.assert_not_awaited()


async def test_native_cli_404_explains_cml_version():
    client = _client()
    client.post = AsyncMock(side_effect=httpx2.HTTPStatusError("nf", request=MagicMock(), response=MagicMock(status_code=404)))
    with pytest.raises(ToolError, match="CML 2.11"):
        await _send_cli_command_native(client, LAB_ID, "R1", "show version", False, 0)


async def test_cli_credentials_require_2_11_1():
    client = _client()
    client.post = AsyncMock(
        side_effect=httpx2.HTTPStatusError("forbid", request=MagicMock(), response=MagicMock(status_code=422))
    )
    with pytest.raises(ToolError, match="2.11.1"):
        await _send_cli_command_native(client, LAB_ID, "R1", "show version", False, 0, password="temporary-password")
    client.post = AsyncMock(return_value="ok")
    await _send_cli_command_native(client, LAB_ID, "R1", "show version", False, 0)
    assert "password" not in client.post.await_args.kwargs["data"]


async def test_cli_credentials_are_ephemeral(caplog):
    client = _client()
    client.post.return_value = "temporary-password enable-secret"
    result = await _send_cli_command_native(
        client, LAB_ID, "R1", "show version", False, 0, username="alice", password="temporary-password", enable_password="enable-secret"
    )
    assert result == "<redacted> <redacted>"
    assert client.post.await_args.kwargs["data"]["password"] == "temporary-password"
    client.post.reset_mock()
    client.post.return_value = "ok"
    await _send_cli_command_native(client, LAB_ID, "R1", "show version", False, 0)
    assert "password" not in client.post.await_args.kwargs["data"]
    assert "temporary-password" not in caplog.text


@pytest.mark.parametrize("http_error", [False, True])
async def test_cli_errors_hide_secrets(caplog, http_error):
    client = _client()
    if http_error:
        response = httpx2.Response(422, text="temporary-password", request=httpx2.Request("POST", "https://cml/cli"))
        error = httpx2.HTTPStatusError("temporary-password", request=response.request, response=response)
    else:
        error = RuntimeError("temporary-password")
    client.post.side_effect = error
    with pytest.raises(ToolError) as caught:
        await _send_cli_command_native(client, LAB_ID, "R1", "show version", False, 0, password="temporary-password")
    assert "temporary-password" not in str(caught.value)
    assert "temporary-password" not in caplog.text


@pytest.mark.parametrize("tool", ["send_cli_command", "send_cli_config_command"])
async def test_public_cli_credentials(monkeypatch, caplog, tool):
    api_client = _client()
    monkeypatch.setattr("cml_mcp.tools.cli.get_cml_client_dep", lambda: api_client)
    server = FastMCP("cli-test")
    register_tools(server)
    args = {"lab_id": LAB_ID, "label": "R1", "commands": "show version"}
    async with Client(server) as client:
        result = await client.call_tool(tool, {**args, "password": "temporary-password"})
        assert result.data == "ok"
        assert api_client.post.await_args.kwargs["data"]["password"] == "temporary-password"
    assert "temporary-password" not in caplog.text
