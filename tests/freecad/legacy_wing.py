"""Test fixture: a wing made the way it was before the single-sketch release, one
sketch per curve and per panel (``Segment`` = -1). The workbench no longer creates
such wings (convert them with *Convert a wing to single sketches*); the engine
still reads them (the Hawker examples are made that way), so the tests build one.
"""
import FreeCAD

from airplanedesign.modules.airPlaneWing.edgeFeature import LEADING, PATH, TRAILING, makeWingSketch
from airplanedesign.modules.airPlaneWing.wpanelObject import WingPanel
from airplanedesign.modules.airPlaneWing.wpanelViewProvider import ViewProviderPanel


def build_legacy_panels(wing, root_rib, path, envelope, items=3):
    """One panel per segment of ``path`` / ``envelope`` (its leading edge chain and
    its trailing edge chain), each with its own path, leading edge and trailing
    edge sketches; the panels are chained (each starts at the tip rib of the
    previous one). Returns the panels."""
    doc = wing.Document
    import Part

    edges = Part.sortEdges(envelope.Shape.Edges)
    count = len(edges[0])
    panels = []
    for i in range(count):
        p_sk = makeWingSketch("path" + str(i), path, PATH, i)
        le_sk = makeWingSketch("leadInEdges" + str(i), envelope, LEADING, i)
        te_sk = makeWingSketch("trailingEdge" + str(i), envelope, TRAILING, i)
        panel = doc.addObject("Part::FeaturePython", "WingPanel" + str(i))
        previous = panels[-1] if panels else None
        base = root_rib if previous is None else previous.Ribs[-1]
        WingPanel(panel, base, p_sk, envelope, le_sk, te_sk, 200, 100, 100, 0, 0, items=items)
        ViewProviderPanel(panel.ViewObject)
        if previous is not None:
            panel.Proxy.addChainProperties(panel, previous)
            panel.Axis = previous.Axis
        wing.WingPanels = list(wing.WingPanels) + [panel]
        doc.recompute()
        panels.append(panel)
    return panels
