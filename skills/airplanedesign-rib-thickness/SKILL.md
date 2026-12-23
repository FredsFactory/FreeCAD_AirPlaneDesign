---
name: airplanedesign-rib-thickness
description: Change the thickness of a rib of an AirPlaneDesign wing and check the result, either with the automation facade (no interface) or by driving the rib editor in a real FreeCAD GUI. Use when asked to thicken ribs, to test the rib editor, or to prove that a change of the rib editor did not break the workflow.
---

# AirPlaneDesign — rib thickness

Two ways, the same result. **You write and diagnose; the script decides pass or fail** — read its `RESULT` JSON and
`ALL OK` / `FAILED`, never judge from a screenshot.

## 1. Without the interface — the facade (`airplanedesign/automation.py`, `API_VERSION` 1)

Call only these functions (names in, JSON out, `{"ok": false, "error": "..."}` for a wrong request, nothing half applied):

| function | does |
|---|---|
| `create_wing(spec, document=None)` | `spec = {"rows": [{"span","root_chord","tip_chord","ribs"}, ...], "profile": "NACA 2412"}` |
| `list_panels(wing, document=None)` | panels and their ribs (`name`, `chord`, `thickness`, `profile`) |
| `set_rib_thickness(rib, mm, scope="rib", side=None, document=None)` | `scope` = `rib` (that rib alone) \| `panel` (the panel that owns the rib); **`wing` is refused: the thickness is set per panel**; one undo step |
| `set_panel_rib_thickness(panel, mm, document=None)` | the `RibThickness` of ONE panel: its ribs get it and keep it when rebuilt; one undo step |
| `apply_planform(wing, shape, ribs=None, document=None)` | `straight`, `elliptic`, `elliptic_te`, `elliptic_le` |
| `check_wing(wing, document=None)` | `problems` (empty = healthy), `invalid` |

Run it in `freecadcmd` or through the MCP bridge (`execute_python`): `from airplanedesign import automation as A`.

## 2. With the interface — the frozen scenario

`tests/freecad/scenarios/rib_thickness.py` opens a temporary copy of `examples/HawkerTempest.FCStd`, double clicks a rib
(the rib editor), types 2.5 mm with scope "This rib", clicks Apply, checks the rib and the wing, undoes ONCE and checks
that everything is back. Widgets are found by `objectName` (`ribEditor`, `scopeRib`, `thicknessSpin`, `applyButton`, ...),
never by their text (it is translated).

**Rules for the MCP bridge**
* Use a **dedicated** FreeCAD instance with no document of the maintainer open. The scenario only creates and closes
  documents named `APD_SCN_*`.
* Run it with `execute_python` and `exec(compile(open(path).read(), path, "exec"), {"__name__": "scenario"})`, not with
  `execute_python_file` (it brought the bridge down once). `path` = `<repo>/tests/freecad/scenarios/rib_thickness.py`.
* In `freecadcmd`: `QT_QPA_PLATFORM=offscreen freecadcmd tests/freecad/scenarios/rib_thickness.py`; the exit code is
  non-zero on failure.
* Parameters (environment): `APD_SCN_THICKNESS`, `APD_SCN_EXPECT`, `APD_SCN_WIDGET` — only to prove the scenario can fail.

**Reading the verdict**: the line `RESULT {...}` has `ok`, `checks`, `failures`, `steps` (each with `ok` and `detail`) and
`screenshot` (a PNG path, **only** when something failed). `ALL OK` or `FAILED: [...]` is the last line.

If a step fails, say which one and why (the `detail`), and propose the fix; do not edit the scenario to make it pass.
When the interface changes, fix `tests/freecad/scenarios/driver.py` (the only file that knows the widgets), not the scenario.
