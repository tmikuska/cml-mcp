from types import SimpleNamespace

import pytest
from fastmcp.exceptions import McpError

import cml_mcp.tools.middleware as mw
from cml_mcp.settings import Settings


def _request(monkeypatch, allowed, host, origin=None):
    monkeypatch.setattr(mw.settings, "cml_mcp_allowed_hosts", allowed)
    headers = {"host": host, **({"origin": origin} if origin else {})}
    monkeypatch.setattr(mw, "get_http_request", lambda: SimpleNamespace(headers=headers))


def test_empty_list_disables_the_check(monkeypatch):
    _request(monkeypatch, [], "evil.example")
    mw.CustomHttpRequestMiddleware._validate_request_host()


def test_listed_host_and_origin_pass_case_insensitively(monkeypatch):
    _request(monkeypatch, ["cml.example.com:9000"], "CML.example.com:9000", "https://cml.example.com:9000")
    mw.CustomHttpRequestMiddleware._validate_request_host()


@pytest.mark.parametrize("host,origin,msg", [("evil.example", None, "Host"), ("cml.example.com", "https://evil.example", "Origin")])
def test_unlisted_host_or_origin_is_rejected(monkeypatch, host, origin, msg):
    _request(monkeypatch, ["cml.example.com"], host, origin)
    with pytest.raises(McpError, match=msg):
        mw.CustomHttpRequestMiddleware._validate_request_host()


def test_env_value_is_comma_separated(monkeypatch):
    monkeypatch.setenv("CML_MCP_ALLOWED_HOSTS", "a.example:9000, b.example")
    assert Settings().cml_mcp_allowed_hosts == ["a.example:9000", "b.example"]
