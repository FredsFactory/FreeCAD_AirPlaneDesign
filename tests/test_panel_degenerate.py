"""Wing panels and degenerate input: each scenario runs in its own ``freecadcmd`` (a native crash must not
take pytest down). See ``tests/freecad/headless_panel_degenerate.py``."""
from pathlib import Path

import pytest

from freecad_runner import assert_passes, needs_freecad, run_script

SCRIPT = Path(__file__).resolve().parent / "freecad" / "headless_panel_degenerate.py"


@needs_freecad
@pytest.mark.parametrize("scenario", ["profile", "loft"])
def test_a_wing_panel_survives_degenerate_input(scenario):
    assert_passes(run_script(SCRIPT, timeout=300, SCENARIO=scenario))
