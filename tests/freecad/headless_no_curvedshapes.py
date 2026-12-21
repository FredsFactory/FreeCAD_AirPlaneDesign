"""Roadmap step 7.3: the wing code no longer needs the CurvedShapes addon.

Blocks ``import CurvedShapes`` (``sys.modules['CurvedShapes'] = None`` makes the import
raise ``ImportError``, as when the addon is not installed) and runs the whole wizard
builder suite: trapezoidal and elliptic wings, twist, intermediate ribs, cavity,
save / reload, analytic chords and areas. Prints ``ALL OK`` when every check passes.
"""
import os
import runpy
import sys

sys.modules["CurvedShapes"] = None  # the addon is "not installed"

HERE = os.path.dirname(os.path.abspath(__file__))
runpy.run_path(os.path.join(HERE, "headless_wizard_build.py"), run_name="__main__")

assert sys.modules["CurvedShapes"] is None, "something re-imported CurvedShapes"
