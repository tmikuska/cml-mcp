# Changelog (CML fork)

Changes of the internal fork `tmikuska/cml-mcp` relative to upstream `xorrkaz/cml-mcp`, newest last. Upstream's own
history is in its GitHub releases. How the fork is maintained: [FORK_MAINTENANCE.md](FORK_MAINTENANCE.md).

## Unreleased (on upstream 0.41.0)

- release/v2.11.1: `create_cml_user` has no `must_change_password` (a 2.12 field) and the node-definition GET
  keeps its 2.11 validation (the CMLDEV-20 `NodeDefinitionResponse` change is 2.12). Tested against `simple`
  `release/v2.11.0` schemas.

- CMLDEV-2100: request-only `username` / `password` / `enable_password` on `send_cli_command` and
  `send_cli_config_command`. Omitted keys keep the 2.11.0 body; 2.11.0 rejects supplied keys with extra=forbid.

- CMLDEV-2107: the 27 MB demo GIF is dropped from the checkout; `FORK_MAINTENANCE.md`, this file and the
  README banner document the fork.

- CMLDEV-776: `just build-cml` builds the wheel packaged into the CML deb.
- CMLDEV-761: CLI commands use the native `POST /labs/{id}/nodes/{id}/cli` API only (CML 2.11). No PyATS, no
  `virl2_client`, no `pyats` extra, no `X-PyATS-*` headers or `PYATS_*` settings.
- CMLDEV-848: live-only MCP tool coverage test for CML 2.11.
- CMLDEV-760: CML schemas are loaded at runtime from the installed `simple_common` / `simple_webserver`.
- CMLDEV-1229: HTTP transport refuses to start without `CML_URL`, `CML_ALLOWED_URLS` or `CML_URL_PATTERN`;
  the image no longer defaults `CML_URL`.
- CMLDEV-1230: HTTP transport binds to `127.0.0.1`; any other address needs `CML_MCP_INSECURE=true`.
- CMLDEV-1230: `tools/list` needs authentication (`CML_MCP_ALLOW_ANON_DISCOVERY=true` to opt out).
- CMLDEV-1230: a configured `CML_MCP_ACL_FILE` that is missing, not owned by the running user or root, or
  group/other-writable denies every tool; the image no longer defaults `CML_MCP_ACL_FILE`.
- CMLDEV-1230: new `CML_MCP_ALLOWED_HOSTS` Host/Origin allow-list (DNS rebinding).
