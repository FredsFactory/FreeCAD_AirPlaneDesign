# Spike 8.1.6 — 3D handles on the wing junctions (2026-12-24)

**Verdict: GO, with the limits below.** Script: `tests/freecad/spike_handles_3d.py` (real interface only, run through the MCP bridge on a dedicated instance; 7 checks, all passed).

| Question | Result |
|---|---|
| A pivy node (`SoSeparator` + `SoTranslation` + `SoSphere`) can be added to the scene graph of the 3D view and removed | yes |
| `view.getPointOnViewport(point)` gives the pixel of a junction (3D → screen) | yes |
| A real mouse press (`QTest.mousePress` on the view's viewport) reaches `view.addEventCallback("SoEvent", ...)` | yes |
| `SoRayPickAction` applied to the scene graph returns the handle, not the wing behind it | yes |
| A value written through `panelEdit.setField` inside `undo.undoStep(doc, label)` is ONE undo step | yes |

**Not proven (to do in 8.1.6 itself):**
- a continuous drag: the spike writes the value once, it does not turn `SoLocation2Event` moves into a value (needs the pixel → point conversion, `view.getPoint(x, y)`, and a projection on the panel's span direction);
- the lifetime of the handles: closing the document, switching document, `live.reload()` and the dock's selection (a handle must follow a recompute, since the junction moves when a span changes);
- clicks that miss a handle must still select / orbit (the callback only observes here, `setHandled` is not used);
- the handle size as the zoom changes (a `SoSphere` of 12 mm is fixed in the scene: scale it from the camera height);
- `QTest` needs `PySide6` (FreeCAD's `PySide` shim has no `QtTest`): only the test needs it, not the handles.

**Shared with 8.3.3** (picking on the underlay): the same two pieces, the callback with `SoRayPickAction` and the projection `getPointOnViewport` / `getPoint`.

## Findings from the real implementation (2026-12-24)

- **The mouse is caught on the 3D widget (Qt event filter), not in the scene graph.** With the *Touchpad* navigation style (and probably others) a left press never reaches `addEventCallbackPivy`: the style turns it into a selection rectangle. The spike's callback only worked because `QTest` events happened to go through a style that lets them through.
- **The handles are picked with `SoRayPickAction` applied to the render manager's scene graph** (`SoRenderManager.getSceneGraph()`), which is what the screen shows: a projection computed from the camera (`projectToScreen`, `view.getPointOnViewport`) is tens of pixels off, up to 120 px. The mouse ray for the drag comes from a `SoCallback` placed first in the handles' group (`action.getLine()`, in the world frame).
- **Keep the pick action alive while reading its result**: `SoPickedPoint` belongs to the action; `Handles._pick` once read it from a temporary and got garbage (a path to freed memory: wrong results, then a FreeCAD crash).
- Pixels: `view.getPointOnViewport` returns **Coin pixels** (device pixels, origin at the bottom left); a Qt mouse event is in logical pixels with the origin at the top left (`x * ratio`, `height - 1 - y * ratio`).
