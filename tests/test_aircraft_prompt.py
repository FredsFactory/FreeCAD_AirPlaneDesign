"""The prompt skeleton (``docs/AIRCRAFT_PROMPT*.md``) follows the API: each function of ``automation.py`` is named in both languages."""
import ast
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _api():
    with open(os.path.join(ROOT, "freecad", "AirPlaneDesign", "automation.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    return [node.name for node in tree.body if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")]


@pytest.mark.parametrize("name", ["AIRCRAFT_PROMPT.md", "AIRCRAFT_PROMPT.fr.md"])
def test_every_function_of_the_api_is_in_the_prompt_skeleton(name):
    with open(os.path.join(ROOT, "docs", name), encoding="utf-8") as f:
        named = set(re.findall(r"`([a-z_]+)`", f.read()))
    assert _api(), "no function found in automation.py"
    assert sorted(set(_api()) - named) == []
