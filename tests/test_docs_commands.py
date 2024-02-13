"""README command reference must name real command groups."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from rookery.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]


def _leaf_commands(parser: argparse.ArgumentParser, prefix: str = "") -> set[str]:
    leaves: set[str] = set()
    for action in parser._actions:
        if not isinstance(action, argparse._SubParsersAction):
            continue
        for name, sub in action.choices.items():
            path = f"{prefix} {name}".strip()
            nested = _leaf_commands(sub, path)
            leaves.update(nested or {path})
    return leaves


def test_readme_documents_every_leaf_command_group() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    leaves = _leaf_commands(build_parser())
    groups = {leaf.split()[0] for leaf in leaves}
    for group in sorted(groups):
        assert f"`{group}" in readme, f"README does not document {group}"
    for leaf in sorted(leaves):
        verb = leaf.split()[-1]
        assert verb in readme, f"README does not mention {leaf}"


def test_guide_examples_use_real_groups() -> None:
    guide = (ROOT / "docs" / "GUIDE.md").read_text(encoding="utf-8")
    groups = {leaf.split()[0] for leaf in _leaf_commands(build_parser())}
    used = set(re.findall(r"python -m rookery --db \S+ ([a-z][a-z-]*)", guide))
    assert used <= groups | {"init"}
    assert "intake" in used
    assert "report" in used
