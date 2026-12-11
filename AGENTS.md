# GitHub Copilot & Claude Code Instructions

This repository is `zwave-js-server-python`, a Python client library for [zwave-js-server](https://github.com/zwave-js/zwave-js-server/). It mirrors the structure and events of Z-Wave JS 1:1 (`Driver`, `Controller`, `Node`, etc.).

## Schema version

- Tests and fixtures reference `MAX_SERVER_SCHEMA_VERSION` / `MIN_SERVER_SCHEMA_VERSION`. Never hardcode the number.
- Helpers that send `schemaVersion` (e.g. `dump-state`) negotiate `min(MAX_SERVER_SCHEMA_VERSION, server_max_schema_version)`. No raw `MAX_SERVER_SCHEMA_VERSION`.

## Tests

- All test function parameters typed. Concrete types (`Client`, `Driver`, `Controller`, `Node`), not `Any`.
- No conditions/branching in tests. Split or `pytest.mark.parametrize`.
- Duplicated test bodies → merge with `pytest.mark.parametrize`.
- Keyword arguments at call sites, unless the positional value is a variable with the same name as the parameter.
- Assert the full expected command payload, not just the return value. `mock_command` matches partially — incomplete assertion passes even when `nodeId`/`endpointIndex` drift.
