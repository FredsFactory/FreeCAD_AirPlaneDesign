"""Every colour the code asks of ``airplanedesign.colors`` exists: they are only read with the interface, where no headless test goes."""
import pathlib
import re

from airplanedesign import colors

ROOT = pathlib.Path(__file__).resolve().parents[1] / "freecad" / "AirPlaneDesign"


def test_every_colour_the_code_uses_exists():
    used = {(name, path.name) for path in ROOT.rglob("*.py") for name in re.findall(r"\bcolors\.([A-Z][A-Z_]*)", path.read_text(encoding="utf-8"))}
    assert used
    missing = sorted((name, where) for name, where in used if not hasattr(colors, name))
    assert not missing
