import pytest

from cml_mcp.settings import validate_http_urls


def test_http_needs_a_cml_url_constraint():
    with pytest.raises(ValueError, match="CML_URL, CML_ALLOWED_URLS, or CML_URL_PATTERN"):
        validate_http_urls(None, [], None)
    validate_http_urls("https://cml.example.com", [], None)
    validate_http_urls(None, ["https://cml.example.com"], None)
    validate_http_urls(None, [], r"^https://cml\.example\.com:443$")
