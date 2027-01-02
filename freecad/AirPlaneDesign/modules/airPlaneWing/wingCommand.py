#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.1
#
# For FreeCAD Versions = or > 0.17 Revision xxxx
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License (LGPL)
# as published by the Free Software Foundation; either version 2 of
# the License, or (at your option) any later version.
# for detail see the LICENCE text file.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Library General Public License for more details.
#
__title__ = "FreeCAD Airplane Design - wingCommand"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.undo import undoStep
import re

from .wingCommon import (  # noqa: F401
    FreeCAD,
    FreeCADGui,
    PROFILE_DIR,
    Part,
    QtCore,
    os,
    smWB_icons_path,
)
from freecad.AirPlaneDesign.modules.airPlaneRib.airPlaneRib import WingRib, ViewProviderWingRib
import Sketcher

from .wingViewProvider import ViewProviderWing
from .wingObject import Wing
from .wpanelCommand import buildSegmentPanel

# Default wing skeleton (mm): span along Y, root chord 200, tip chord 100
ROOT_CHORD = 200.0
SEMI_SPAN = 500.0
LEADING_EDGE_SWEEP = 0.0  # no sweep by default: the path and the leading edge coincide
TIP_CHORD = 100.0
NACA_POINTS = 40  # points per surface of a generated NACA profile
DEFAULT_INTERMEDIATE_RIBS = 0  # ribs between the root rib and the tip rib of a new wing
DEFAULT_ITEMS = DEFAULT_INTERMEDIATE_RIBS + 2  # all the ribs of the first panel


def createWingSkeleton(doc, wing, stations=None, profile=None):
    """Create the objects the wing is built from and link them to ``wing``.

    * a root rib (``profile``, NACA 2412 by default, chord of the first station) at
      the origin,
    * ``WingPath``: one sketch in the YZ plane, the line the ribs are distributed
      along (span along Y, dihedral along Z); it holds only span and height, so it
      stays at X = 0 whatever the sweep,
    * ``WingLeadingEdge`` and ``WingTrailingEdge``: one sketch each.

    ``stations``: ``(y, z, x_nose, chord)`` of the root and then of the tip of every
    panel; the three sketches get one segment per panel, joined end to start (the
    segments of two neighbouring panels share their end point, so moving a junction
    moves both sections). By default one panel (``SEMI_SPAN``, ``ROOT_CHORD`` to
    ``TIP_CHORD``, no sweep: the path and the leading edge coincide). Returns
    ``(root_rib, path, leading_edge, trailing_edge)``.
    """
    V = FreeCAD.Vector
    if stations is None:
        stations = [
            (0.0, 0.0, 0.0, ROOT_CHORD),
            (SEMI_SPAN, 0.0, LEADING_EDGE_SWEEP, TIP_CHORD),
        ]
    if len(stations) < 2:
        raise ValueError("a wing needs at least two stations (root and tip)")

    root_rib = doc.addObject("Part::FeaturePython", "WingRootRib")
    profile = profile or os.path.join(PROFILE_DIR, "naca", "naca2412.dat")
    naca = re.fullmatch(r"(?:naca)?\s*(\d{4,5})", str(profile).strip(), re.IGNORECASE)
    if naca:  # a NACA 4 or 5 digit code: the profile is generated (finer than most .dat files)
        profile, generated, points = naca.group(1), True, NACA_POINTS
    else:
        generated, points = False, 0
    WingRib(
        root_rib,
        profile,
        generated,
        points,
        float(stations[0][3]),
        0,
        0,
        0,
        0,
        0,
        0,
    )
    if root_rib.ViewObject is not None:
        ViewProviderWingRib(root_rib.ViewObject)

    def sketch(name, points, placement=None):
        sk = doc.addObject("Sketcher::SketchObject", name)
        sk.Label = name
        if placement is not None:
            sk.Placement = placement
        inverse = sk.Placement.inverse()
        local = [inverse.multVec(V(*p)) for p in points]
        for a, b in zip(local[:-1], local[1:]):
            sk.addGeometry(Part.LineSegment(a, b), False)
        for index in range(len(local) - 2):
            sk.addConstraint(Sketcher.Constraint("Coincident", index, 2, index + 1, 1))
        return sk

    # The path lies in the YZ plane (sketch x -> wing span Y, sketch y -> height Z):
    # span along the first, dihedral along the second. Sweep and chord are
    # drawn in the XY plane by the two edge sketches.
    path = sketch(
        "WingPath",
        [(0, y, z) for y, z, _x, _c in stations],
        FreeCAD.Placement(V(0, 0, 0), FreeCAD.Rotation(0.5, 0.5, 0.5, 0.5)),
    )
    leading = sketch("WingLeadingEdge", [(x, y, 0) for y, _z, x, _c in stations])
    trailing = sketch("WingTrailingEdge", [(x + c, y, 0) for y, _z, x, c in stations])

    wing.RootRib = root_rib
    wing.PathSketch = path
    wing.LeadingEdgeSketch = leading
    wing.TrailingEdgeSketch = trailing
    wing.WingEdges = [path, leading, trailing]
    doc.recompute()
    return root_rib, path, leading, trailing


def selectedBase():
    """The object selected when the command runs (the plane the wing hangs from), or None."""
    selection = FreeCADGui.Selection.getSelectionEx()
    return FreeCAD.ActiveDocument.getObject(selection[0].ObjectName) if selection else None


def createWing(base=None, frame=True):
    """The work of the *Create/Add a wing* command, as ONE undo step: a wing with its skeleton and its first panel, hung on ``base`` (a plane)
    when there is one, in a frame of its own (a container at the identity: the wing does not move; ``frame=False`` for none), which is what the tree of the aircraft
    shows. Returns the wing."""
    doc = FreeCAD.ActiveDocument
    with undoStep(doc, translate("UndoStep", "Create a wing")):
        obj = doc.addObject("Part::FeaturePython", "Wing")
        Wing(obj, [])
        if obj.ViewObject is not None:  # no view without the interface
            ViewProviderWing(obj.ViewObject)
        createWingSkeleton(doc, obj)

        if base is not None and "Wings" in base.PropertiesList:  # the plane
            wings = list(base.Wings or [])
            base.Wings = wings + [obj] if wings else obj
            group = list(base.Group or [])
            base.Group = group + [obj] if group else obj

        # First panel = segment 0 of the three sketches: root rib + tip rib.
        buildSegmentPanel(obj, 0, items=DEFAULT_ITEMS)  # tip rib: WingTipRib
        if frame:
            from .wingFrame import showFrame, wrapWing

            wrapWing(obj)
            showFrame(obj, base if (base is not None and "Wings" in base.PropertiesList) else None)
    return obj


class CommandWing:
    "the Wing command definition"

    def GetResources(self):
        iconpath = os.path.join(smWB_icons_path, "wing2.png")
        return {
            "Pixmap": iconpath,
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignWing", "Create/Add a wing to plane, select a plane and clic"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        wing = createWing(selectedBase())
        self.show(wing)

    @staticmethod
    def show(wing):
        """Select the new wing and fit the view (the part of the command that needs the interface)."""
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(wing)
        FreeCAD.Gui.activeDocument().activeView().viewAxonometric()
        FreeCAD.Gui.SendMsgToActiveView("ViewFit")


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignWing", CommandWing())
