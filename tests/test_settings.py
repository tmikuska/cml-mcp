from ipaddress import ip_address

import pytest

from cml_mcp.settings import validate_http_bind, validate_http_urls


@pytest.mark.parametrize("bind", ["127.0.0.1", "::1"])
def test_loopback_bind_needs_no_opt_in(bind):
    validate_http_bind(ip_address(bind), insecure=False)


@pytest.mark.parametrize("bind", ["0.0.0.0", "::", "10.1.2.3"])
def test_non_loopback_bind_is_refused_without_insecure(bind):
    with pytest.raises(ValueError, match="CML_MCP_INSECURE"):
        validate_http_bind(ip_address(bind), insecure=False)
    validate_http_bind(ip_address(bind), insecure=True)


def test_http_needs_a_cml_url_constraint():
    with pytest.raises(ValueError, match="CML_URL, CML_ALLOWED_URLS, or CML_URL_PATTERN"):
        validate_http_urls(None, [], None)
    validate_http_urls("https://cml.example.com", [], None)
    validate_http_urls(None, ["https://cml.example.com"], None)
    validate_http_urls(None, [], r"^https://cml\.example\.com:443$")
