"""Test that require_schema values are above the minimum server schema version."""

import ast
from pathlib import Path

import pytest

import zwave_js_server
from zwave_js_server.const import MIN_SERVER_SCHEMA_VERSION

SEND_COMMAND_FUNCTIONS = {
    "async_send_command",
    "async_send_command_no_wait",
    "_async_send_command",
}


def _call_name(node: ast.Call) -> str | None:
    """Return the name of the called function."""
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    if isinstance(node.func, ast.Name):
        return node.func.id
    return None


def _is_allowed(node: ast.expr) -> bool:
    """Return if a require_schema value can still fail the schema check."""
    if isinstance(node, ast.Name):
        # Passing on the parameter.
        return node.id == "require_schema"
    return (
        isinstance(node, ast.Constant)
        and type(node.value) is int
        and node.value > MIN_SERVER_SCHEMA_VERSION
    )


def _require_schema_values(tree: ast.AST) -> list[ast.expr]:
    """Return all values that are given as require_schema in a tree."""
    values: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            values.extend(
                keyword.value
                for keyword in node.keywords
                if keyword.arg == "require_schema"
            )
            if _call_name(node) in SEND_COMMAND_FUNCTIONS:
                # require_schema can be passed by position after the command.
                values.extend(
                    arg
                    for arg in node.args
                    if isinstance(arg, ast.Constant) and type(arg.value) is int
                )
        elif isinstance(node, ast.Assign):
            if any(
                isinstance(target, ast.Name) and target.id == "require_schema"
                for target in node.targets
            ):
                values.append(node.value)
        elif isinstance(node, ast.arguments):
            # Parameter defaults; only None is allowed for the parameter.
            positional = [*node.posonlyargs, *node.args]
            defaults = [
                *zip(positional[len(positional) - len(node.defaults) :], node.defaults),
                *zip(node.kwonlyargs, node.kw_defaults),
            ]
            values.extend(
                default
                for arg, default in defaults
                if arg.arg == "require_schema"
                and default is not None
                and not (isinstance(default, ast.Constant) and default.value is None)
            )
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "require_schema"
            and node.value is not None
        ):
            values.append(node.value)
    return values


def _find_dead_require_schema(source: str) -> list[int]:
    """Return the lines of require_schema values that can't fail the check."""
    return sorted(
        value.lineno
        for value in _require_schema_values(ast.parse(source))
        if not _is_allowed(value)
    )


def test_no_dead_require_schema() -> None:
    """Test that the package has no require_schema at or below the minimum.

    Remove each require_schema value that this test reports when the minimum
    server schema version is raised.
    """
    package = Path(zwave_js_server.__file__).parent
    findings = {
        str(path.relative_to(package)): lines
        for path in sorted(package.rglob("*.py"))
        if (lines := _find_dead_require_schema(path.read_text()))
    }

    assert findings == {}


@pytest.mark.parametrize(
    ("source", "lines"),
    [
        (f"cmd(require_schema={MIN_SERVER_SCHEMA_VERSION + 1})", []),
        ("cmd(require_schema=require_schema)", []),
        ("client.async_send_command(cmd, require_schema)", []),
        ('_async_send_command(client, "set_value", nodes)', []),
        (
            f"client.async_send_command(cmd, {MIN_SERVER_SCHEMA_VERSION + 1})",
            [],
        ),
        ("client.other_command(cmd, 1)", []),
        ("_async_send_command(client, cmd, nodes, True)", []),
        ("def f(require_schema: int | None = None): pass", []),
        ("def f(*, require_schema: int | None = None): pass", []),
        ("def f(require_schema: int = 1): pass", [1]),
        ("def f(*, require_schema: int = 1): pass", [1]),
        (f"cmd(require_schema={MIN_SERVER_SCHEMA_VERSION})", [1]),
        ("cmd(require_schema=1)", [1]),
        ("cmd(\n    {},\n    require_schema=1,\n)", [3]),
        ("cmd(require_schema=other)", [1]),
        ("cmd(require_schema=None)", [1]),
        ("require_schema = 1", [1]),
        ("require_schema: int = 1", [1]),
        (f"client.async_send_command(cmd, {MIN_SERVER_SCHEMA_VERSION})", [1]),
        ("send_command_no_wait = client.async_send_command_no_wait(cmd, 1)", [1]),
    ],
)
def test_find_dead_require_schema(source: str, lines: list[int]) -> None:
    """Test that the scan finds require_schema values at or below the minimum."""
    assert _find_dead_require_schema(source) == lines
