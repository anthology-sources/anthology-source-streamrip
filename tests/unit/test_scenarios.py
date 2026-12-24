"""Every ``scenario`` marker names a scenario that exists (AGENTS.md)."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
SPECS = ("openspec/specs/*/spec.md", "openspec/changes/*/specs/*/spec.md")


def scenarios() -> set[str]:
    found = set()
    for spec in (path for pattern in SPECS for path in ROOT.glob(pattern)):
        requirement = ""
        for line in spec.read_text().splitlines():
            if match := re.match(r"### Requirement: (.+)", line):
                requirement = match[1]
            elif match := re.match(r"#### Scenario: (.+)", line):
                found.add(f"{spec.parent.name} > {requirement} > {match[1]}")
    return found


def references() -> dict[str, str]:
    """The markers of all tests, with the file that holds them."""
    found = {}
    for path in ROOT.glob("tests/**/test_*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "scenario"
            ):
                found[ast.literal_eval(node.args[0])] = path.name
    return found


def test_markers_name_existing_scenarios() -> None:
    named, existing = references(), scenarios()

    assert named
    assert {name: file for name, file in named.items() if name not in existing} == {}
