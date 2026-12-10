from types import SimpleNamespace

import pytest
from fastmcp.exceptions import McpError

import cml_mcp.tools.middleware as mw


@pytest.fixture
def no_credentials(monkeypatch):
    monkeypatch.setattr(mw.settings, "cml_url", None)
    monkeypatch.setattr(mw, "get_http_headers", lambda include=None: {})
    monkeypatch.setattr(mw, "get_http_request", lambda: (_ for _ in ()).throw(RuntimeError()))


async def _on_request(method: str):
    reached = []

    async def call_next(context):
        reached.append(context.method)
        return "ok"

    result = await mw.CustomHttpRequestMiddleware().on_request(SimpleNamespace(method=method), call_next)
    return result, reached


async def test_tools_list_requires_credentials_by_default(monkeypatch, no_credentials):
    monkeypatch.setattr(mw.settings, "cml_mcp_allow_anon_discovery", False)
    with pytest.raises(McpError, match="tools/list requires authentication"):
        await _on_request("tools/list")


async def test_tools_list_is_anonymous_when_opted_in(monkeypatch, no_credentials):
    monkeypatch.setattr(mw.settings, "cml_mcp_allow_anon_discovery", True)
    assert await _on_request("tools/list") == ("ok", ["tools/list"])


async def test_handshake_stays_anonymous(monkeypatch, no_credentials):
    monkeypatch.setattr(mw.settings, "cml_mcp_allow_anon_discovery", False)
    assert await _on_request("initialize") == ("ok", ["initialize"])
