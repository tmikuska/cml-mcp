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

from enum import StrEnum
from ipaddress import IPv4Address, IPv6Address
from typing import Annotated

from pydantic import AnyHttpUrl, Field, IPvAnyAddress, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class TransportEnum(StrEnum):
    """Transport types supported by the MCP server."""

    HTTP = "http"
    STDIO = "stdio"


class Settings(BaseSettings):
    """Settings for the CML MCP server."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    cml_url: AnyHttpUrl | None = Field(default=None, description="URL of the Cisco Modeling Labs server")
    cml_username: str | None = Field(default=None, description="Username for CML server authentication")
    cml_password: str | None = Field(default=None, description="Password for CML server authentication")
    cml_jwt: str | None = Field(
        default=None,
        description=(
            "CML API token (JWT) used instead of CML_USERNAME/CML_PASSWORD. "
            "Mutually exclusive with CML_USERNAME/CML_PASSWORD. Can be replaced at runtime via the "
            "'set_cml_jwt' MCP tool without restarting the server."
        ),
    )
    cml_verify_ssl: bool = Field(
        default=True,
        description="Whether to verify the CML server's SSL certificate",
    )
    cml_mcp_transport: TransportEnum = Field(
        default=TransportEnum.STDIO,
        description="Transport type for the MCP server",
    )
    cml_mcp_bind: IPvAnyAddress = Field(
        default_factory=lambda: IPv4Address("127.0.0.1"),
        description=(
            "IP address to bind the MCP server when transport is HTTP. Defaults to loopback; any other address"
            " also requires CML_MCP_INSECURE=true."
        ),
    )
    cml_mcp_insecure: bool = Field(
        default=False,
        description=(
            "HTTP transport only. Must be true to bind to a non-loopback address (CML_MCP_BIND), which exposes the"
            " server to the network. Put TLS and network access control in front of it."
        ),
    )
    cml_mcp_port: int = Field(
        default=9000,
        description="Port to bind the MCP server when transport is HTTP",
    )
    cml_allowed_urls: list[AnyHttpUrl] = Field(
        default_factory=list,
        description="List of allowed CML server URLs when transport is HTTP.  Empty list allows any URL.",
    )
    cml_url_pattern: str | None = Field(
        default=None,
        description=(
            "Regex the canonical 'scheme://host:port' origin must fully match when transport is HTTP"
            " (e.g., '^https://cml\\.example\\.com:443$')."
        ),
    )
    cml_mcp_acl_file: str | None = Field(
        default=None,
        description="Path to a YAML file specifying access control lists for various MCP capabilities (only used in HTTP transport mode).",
    )
    cml_mcp_allow_unauthenticated: bool = Field(
        default=False,
        description=(
            "HTTP transport only. When True, requests that omit X-Authorization fall back to CML_USERNAME/CML_PASSWORD"
            " from the server environment. The fallback applies only to the statically configured CML_URL; requests"
            " that supply their own X-CML-Server-URL never receive these credentials, so the configured identity"
            " cannot be exfiltrated to a client-chosen server. This lets any client that can reach the port act as"
            " that identity. Only enable for trusted single-tenant deployments."
        ),
    )
    cml_mcp_allow_anon_discovery: bool = Field(
        default=False,
        description=(
            "HTTP transport only. When True, unauthenticated clients may call tools/list, so a skills registry can"
            " enumerate the tools without credentials. Tool calls always require authentication. Default False"
            " requires authentication for tools/list."
        ),
    )
    cml_mcp_allowed_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=list,
        description=(
            "Comma-separated Host/Origin values (host[:port]) accepted on HTTP requests, to defend against DNS"
            " rebinding. Empty disables the check; set it whenever the server is reachable from a browser."
        ),
    )
    cml_session_ttl: int = Field(
        default=3600,
        description="Idle time in seconds before a cached CML client session expires (only applicable in HTTP transport mode).",
    )
    cml_pcap_max_size_bytes: int = Field(
        default=67108864, description="Maximum PCAP size in bytes that get_packet_capture_data will return (64 MiB)"
    )

    @field_validator("cml_mcp_allowed_hosts", mode="before")
    @classmethod
    def _split_allowed_hosts(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


def validate_stdio_auth(cml_url: str | None, cml_username: str | None, cml_password: str | None, cml_jwt: str | None) -> None:
    """Validate the stdio-transport auth configuration, raising ValueError on any conflict.

    Extracted from the module-level startup check so the mutual-exclusion rules between
    CML_JWT and CML_USERNAME/CML_PASSWORD can be unit-tested without re-importing the module.
    """
    if not cml_url:
        raise ValueError("CML_URL must be set when using stdio transport")
    has_userpass = bool(cml_username or cml_password)
    has_jwt = bool(cml_jwt)
    if has_userpass and has_jwt:
        raise ValueError(
            "CML_JWT cannot be combined with CML_USERNAME/CML_PASSWORD. Configure exactly one authentication method for stdio transport."
        )
    if not has_userpass and not has_jwt:
        raise ValueError("Either CML_JWT, or both CML_USERNAME and CML_PASSWORD, must be set when using stdio transport")
    if has_userpass and not (cml_username and cml_password):
        raise ValueError("CML_USERNAME and CML_PASSWORD must both be set together when not using CML_JWT")


def validate_http_bind(bind: IPv4Address | IPv6Address, insecure: bool) -> None:
    """Refuse a non-loopback HTTP bind unless CML_MCP_INSECURE is set, raising ValueError."""
    if not bind.is_loopback and not insecure:
        raise ValueError(
            f"CML_MCP_BIND is {bind}, a non-loopback address, but CML_MCP_INSECURE is not true."
            " Refusing to expose the HTTP transport to the network unless CML_MCP_INSECURE=true is set explicitly."
        )


def validate_http_urls(cml_url: object, allowed_urls: list, url_pattern: str | None) -> None:
    """Require a way to constrain which CML server clients can point the server at, raising ValueError.

    Without one of these the middleware cannot limit a client-supplied X-CML-Server-URL, so a remote
    caller could redirect credential POSTs to a server of its choosing.
    """
    if not cml_url and not allowed_urls and not url_pattern:
        raise ValueError("At least one of CML_URL, CML_ALLOWED_URLS, or CML_URL_PATTERN must be set when using HTTP transport")


settings = Settings()
if settings.cml_mcp_transport == TransportEnum.HTTP:
    validate_http_bind(settings.cml_mcp_bind, settings.cml_mcp_insecure)
    validate_http_urls(settings.cml_url, settings.cml_allowed_urls, settings.cml_url_pattern)
if settings.cml_mcp_transport == TransportEnum.STDIO:
    validate_stdio_auth(settings.cml_url, settings.cml_username, settings.cml_password, settings.cml_jwt)
