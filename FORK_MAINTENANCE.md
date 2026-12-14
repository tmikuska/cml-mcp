# CML fork maintenance

`tmikuska/cml-mcp` is a fork of the open-source MCP server
[`xorrkaz/cml-mcp`](https://github.com/xorrkaz/cml-mcp) (a personal repository; there is no
CiscoDevNet mirror). The CML monorepo consumes it as the submodule `simple/packaging/mcp_server`.

The branch layout matches [virl2-client](https://github.com/CiscoDevNet/virl2-client): `dev` is ongoing
development, `main` is public/released. The only extra remote is xorrkaz — public `main` lives there
(and is mirrored on this fork so GitHub fork-sync and `git merge main` into `dev` work the same way).

The aim: keep the fork **small, explainable and cheap to sync**. Standing differences from upstream
are **internal** commits (a reason they cannot go upstream, table below). Upstreamable work still
lands on `dev` first so CML can test it; it is published to `xorrkaz/cml-mcp` only when the required
CML version has shipped, then merged back.

`git log --oneline main..dev` and `git diff --stat main dev` are the real size of the fork.
If either grows without a row in the table below, something is wrong.

## Remotes and branches

| Name     | URL                                       | Purpose                         |
| -------- | ----------------------------------------- | ------------------------------- |
| `origin` | `https://github.com/tmikuska/cml-mcp.git` | the fork (what `simple` pins)   |
| `up`     | `https://github.com/xorrkaz/cml-mcp.git`  | upstream                        |

Keep full history (no shallow clones); merges against upstream need the merge base.

| Branch       | Meaning |
| ------------ | ------- |
| `dev`        | Ongoing development. What `simple` pins (`branch = dev`). Same role as virl2-client `dev`. Never force-pushed after the 2026-12-12 rewrite. |
| `main`       | Tracking copy of `xorrkaz/cml-mcp:main`. Fast-forward only from `up/main`. Same role as virl2-client `main`. |
| `CMLDEV-*`   | Topic branches. Off `dev` for fork PRs; off `main` when publishing to xorrkaz after a CML release. Same names as virl2-client. |
| `release/v*` | Historical per-release squashes (up to 2.11.0). Do not extend. |
| `legacy/*`   | Pre-rewrite pins so old submodule SHAs stay reachable; do not bisect through them. |

`dev` was rebuilt on 2026-12-10 as a linear series on top of `up/main` (one commit per ticket, this
file first) and moved off `main` on 2026-12-12 so `main` can track xorrkaz again. From now on `dev`
is never force-pushed and `main` is never rewritten — only fast-forwarded from upstream.

## Internal commits (stay in the fork)

One row per commit, added by that commit.

| Commit subject | Why it cannot go upstream |
| -------------- | ------------------------- |
| CMLDEV-2107: Document the fork and drop the demo GIF | This file, `CHANGELOG.md` and the README banner exist only in the fork. The 27 MB GIF bloats the submodule checkout; it stays in upstream history. |
| CMLDEV-776: Add a build-cml recipe | `just build-cml` is the wheel build the CML pipeline uses (upstream builds a PyPI package and Docker image instead). |
| CMLDEV-761: Use the native /cli API only, drop PyATS and virl2_client | Needs a CML 2.11 controller. Upstream supports older controllers and users who rely on PyATS (`pyats` extra, `X-PyATS-*` headers, `PYATS_*`). Also removes `virl2_client` and `openssh-client` from the image. |
| CMLDEV-848: Add the live MCP tool coverage test for CML 2.11 | Live-only test against a 2.11 controller; not meaningful upstream. |
| CMLDEV-760: Load CML schemas at runtime via an import hook | Inside CML the real `simple_common`/`simple_webserver` packages exist; the bundled `cml_mcp/cml/` copies are deleted and aliased by `_CMLSchemaFinder` in `__init__.py`. Carries the adaptations to the real schemas (strict mocks, root `conftest.py` for the monorepo runner). |
| CMLDEV-1229: Require a CML URL constraint for HTTP, drop the default CML_URL | Upstream image defaults `CML_URL` to a placeholder host and accepts any client URL when no allow-list is set. |
| CMLDEV-1230: Harden the HTTP transport defaults | Four behaviours upstream does not want as defaults: (1) Upstream continues without ACLs when the configured file is missing. Here a configured path is a promise to enforce one; also checks owner and group/other-write bits. (2) Upstream defaults to `0.0.0.0` so the stock container is reachable and supports many more deployments. A non-loopback bind needs `CML_MCP_INSECURE=true`. (3) Upstream lets anonymous clients enumerate tools (skills registries). Opt back in with `CML_MCP_ALLOW_ANON_DISCOVERY=true`. (4) Companion to the loopback default; upstream has not asked for it. |

Every fork commit subject starts with its Jira key (`CMLDEV-2107:` for the fork setup, the ticket of the change otherwise).

## Where work lands

Same commands as virl2-client; xorrkaz is the extra remote that owns public `main`.

1. **Land on `dev` first** (fork PR, branch `CMLDEV-<ticket>-…`). That is how we test against
   unreleased CML (ISO/PKG, Jenkins, live controllers). Do not open a PR on `xorrkaz/cml-mcp` for a
   feature that needs a CML version that has not shipped — public MCP users would call unsupported
   controller APIs.
2. **Publish to xorrkaz at CML release.** After the required CML version is out, branch from `main`
   (same `CMLDEV-*` name), port the *upstreamable* slice (tool signatures, version gates, docs),
   and PR to xorrkaz. Port; do not cherry-pick fork commits that also drop PyATS or add the import
   hook. Public-repo defaults (`0.0.0.0`, username/password, PyATS, older CML versions) must keep
   working upstream. virl2-client instead merges `dev` into `main` in the same repo.
3. **A change that is backward compatible with currently-released CML** can go public without
   waiting for the next CML release.
4. **Fixes for features already on `xorrkaz/main`** can be backported there independently of a CML
   release. When they merge, fast-forward fork `main` and merge `main` into `dev` so the fork does
   not need a second feature commit.
5. Fork-only commits (this file, native-only CLI, import hook, `build-cml`, transport defaults)
   stay in the table above forever.

## Versioning

`pyproject.toml` keeps upstream's version (currently 0.41.0): the fork has no version of its own and no git
tags, and `simple` pins a commit of `dev`. [CHANGELOG.md](CHANGELOG.md) lists the fork-visible changes
(internal commits, security-relevant upstream syncs) under *Unreleased*; add an entry in the same commit
as the change.

## Steady state: syncing with upstream

Sync **before every CML release branch cut** and whenever an upstream PR of ours merges.

```bash
git fetch origin up
git checkout main
git merge --ff-only up/main  # public; same role as virl2-client main
git push origin main         # fast-forward only
git checkout dev
git merge main               # public → internal; same as virl2-client
S=<simple checkout>          # tests run against the real schemas
PYTHONPATH=$S/webserver:$S/simple_common CML_URL=https://localhost CML_USERNAME=cml2 \
    CML_PASSWORD=cml2cml2 USE_MOCKS=true uv run python -m pytest -q --inline-snapshot=disable
git push origin dev          # fast-forward only
```

Then bump `simple/packaging/mcp_server` to the new `dev` (a forward move, so the submodule guard
accepts it). Test against `simple` `main` on `dev` (`must_change_password` is a 2.12 field);
`release/v2.11.1` drops it and is tested against `simple` `release/v2.11.0`.

Why merge `main` into `dev` and not rebase: a rebase rewrites every fork commit, so the SHA pinned by
`simple` becomes unreachable. History is therefore not linear (one merge commit per sync). If a clean
series is ever needed, rebuild a stack on `main` (one commit per change) and bring it into `dev` with
a tree-replacing merge (`git commit-tree <stack-tree> -p dev -p <stack-tip>`); never rewrite `dev`.

Conflict hot spots after a sync:

* `tools/middleware.py`, `tools/dependencies.py`, `settings.py`, `cml_client.py`: internal hardening
  touches the same regions as upstream auth/transport work. Take upstream's version of a hunk and
  re-apply the fork's rule on top.
* `tools/cli.py`: the fork talks only to the native `/cli` API. Keep `_run_cli`/`_send_cli_command_native`
  and adopt any upstream tool *signature* or docstring change.
* `pyproject.toml`, `uv.lock`: take upstream's, re-apply the fork's dependency set (no `virl2_client`,
  no `pyats` extra; `httpx` stays in the dev group for the tests) and the `+cml.N` version, then run
  `uv lock` instead of resolving the lock by hand.
* `tests/mocks/*.json`, `tests/conftest.py`: if upstream regenerates fixtures, re-apply the strict-schema fixes.
* `src/cml_mcp/cml/**`: exists only upstream. Resolve every conflict by keeping it **deleted**.

New upstream code that imports from `cml_mcp.cml.simple_webserver` needs nothing special (the import
hook resolves it), but run the suite against the real schemas after every sync: `test_schema_drift.py`
catches drift between upstream's bundled copy and the real one.

Never edit or amend a commit that has been pushed to `dev`; add a new commit instead.
