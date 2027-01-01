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
__title__ = "FreeCAD Airplane Design - wing panel object"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

# Import des modules FreeCAD avec autocomplétion
try:
    # Import direct si dans FreeCAD
    import FreeCADGui
    import FreeCAD
    from FreeCAD import Vector
    import Part
    import Draft

    # Import du module d'autocomplétion pour une meilleure expérience de développement
    from freecad.AirPlaneDesign.freecad_imports import App, Gui, Console
except ImportError:
    # Import des stubs si hors FreeCAD (pour l'autocomplétion VS Code)
    from freecad.AirPlaneDesign.freecad_imports import App, Gui, Vector, Part

    FreeCAD = App  # Alias pour compatibilité
    FreeCADGui = Gui  # Alias pour compatibilité

from PySide import QtCore
import math


from freecad.AirPlaneDesign.modules.airPlaneRib.ribObject import DEFAULT_RIB_THICKNESS
from freecad.AirPlaneDesign.modules.airPlaneRib.airPlaneRib import WingRib, ViewProviderWingRib
from .panelCommon import epsilon
from .panelGeometry import (
    distribute,
    getNormal,
    makeSurfaceSolid,
    orientedSegments,
    scaleByBoundbox2,
)

#################################################
#
#  This module provides tools to build a wing panel
#
#################################################
if open.__module__ in ["__builtin__", "io", "_io"]:
    pythonopen = open

from freecad.AirPlaneDesign.paths import PROFILE_DIR

_wingRibProfilDir = PROFILE_DIR
class WingPanel:
    _warned = set()  # (curve, crossings) already reported
    def __init__(
        self,
        obj,
        _rootRib,
        _path,
        _envelope,
        _leadingedge,
        _traillingedge,
        _rootChord=200,
        _tipChord=100,
        _panelLength=100,
        _tipTwist=0,
        _dihedral=0,
        axis=Vector(0.0, 0.0, 0.0),
        items=5,
        OffsetStart=0,
        OffsetEnd=0,
        _distribution="linear",
        _distributionReverse=False,
        extract=False,
        Twist=0,
        _ribs=[],
        segment=-1,
    ):

        # _rootRib,_tipRib,
        """Add some custom properties to our box feature"""

        # first, so that the ribs are never built for the wrong segment
        obj.addProperty(
            "App::PropertyInteger",
            "Segment",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property",
                "Segment of the leading-edge, trailing-edge and path sketches that "
                "this panel uses (-1: those sketches hold this panel only)",
            ),
        ).Segment = segment
        obj.addProperty(
            "App::PropertyLink",
            "Base",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Rib of the panel"),
        ).Base = _rootRib  #
        obj.addProperty(
            "App::PropertyLink",
            "Envelope",
            "WPRibs",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Eveloppe of wing"),
        ).Envelope = _envelope
        obj.addProperty(
            "App::PropertyLink",
            "Path",
            "WPRibs",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Path of wing"),
        ).Path = _path

        # generated Ribs
        obj.addProperty(
            "App::PropertyLinkList",
            "Ribs",
            "WPRibs",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Ribs of the panel"),
        ).Ribs = _ribs

        # need to convert into function not attributes
        obj.addProperty(
            "App::PropertyLength",
            "TipChord",
            "WPRibs",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Chord"),
        ).TipChord = _tipChord
        obj.addProperty(
            "App::PropertyLength",
            "RootChord",
            "WPRibs",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Root Chord"),
        ).RootChord = _rootChord
        obj.addProperty(
            "App::PropertyLength",
            "PanelLength",
            "Design",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Panel Length"),
        ).PanelLength = _panelLength

        # need to convert into function not attributes
        obj.addProperty(
            "App::PropertyVector", "Axis", "WingPanel", "Direction axis"
        ).Axis = axis
        obj.addProperty(
            "App::PropertyLinkList", "Hullcurves", "WingEdge", "Bounding curves"
        ).Hullcurves = [_leadingedge, _traillingedge]

        # leadingEdge : bord d'attaque
        obj.addProperty(
            "App::PropertyLinkList",
            "Edges",
            "WingEdges",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property", "Select the leading edge of the panal, line or Spline"
            ),
        ).Edges = []
        obj.addProperty(
            "App::PropertyLink",
            "LeadingEdge",
            "WingEdges",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property", "Select the leading edge of the panal, line or Spline"
            ),
        ).LeadingEdge = _leadingedge
        # trailing edge : bord de fuite
        obj.addProperty(
            "App::PropertyLink",
            "TrailingEdge",
            "WingEdges",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property", "Select the trailing edge of the panel, line or Spline"
            ),
        ).TrailingEdge = _traillingedge

        obj.addProperty(
            "App::PropertyAngle",
            "TipTwist",
            "Design",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Twist"),
        ).TipTwist = _tipTwist
        obj.addProperty(
            "App::PropertyAngle",
            "Dihedral",
            "Design",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Dihedral"),
        ).Dihedral = _dihedral
        # obj.addProperty("App::PropertyLinkList","Ribs","WingPanel",QtCore.QT_TRANSLATE_NOOP("App::Property","list of ribs")).Ribs=[]

        obj.addProperty(
            "App::PropertyBool",
            "Solid",
            "Design",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Solid"),
        ).Solid = False
        obj.addProperty(
            "App::PropertyBool",
            "Surface",
            "Design",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Surface"),
        ).Surface = False
        obj.addProperty(
            "App::PropertyBool",
            "Structure",
            "Design",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Surface"),
        ).Structure = False

        obj.addProperty(
            "App::PropertyQuantity", "Items", "Design", "Nr. of array items"
        ).Items = items
        self._addIntermediateRibs(obj, items)
        self._addMinTipChord(obj)
        self._addRootIncidence(obj)
        self._addRibThickness(obj, DEFAULT_RIB_THICKNESS)  # a panel saved before has none: _addRibThickness(obj) gives it 0 when it is loaded
        obj.addProperty(
            "App::PropertyFloat",
            "OffsetStart",
            "Design",
            "Offset of the first part in Axis direction",
        ).OffsetStart = OffsetStart
        obj.addProperty(
            "App::PropertyFloat",
            "OffsetEnd",
            "Design",
            "Offset of the last part from the end in opposite Axis direction",
        ).OffsetEnd = OffsetEnd

        obj.addProperty(
            "App::PropertyFloat", "Twist", "Design", "Rotate around Axis in degrees"
        ).Twist = Twist

        obj.addProperty(
            "App::PropertyEnumeration",
            "Distribution",
            "Design",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property", "Algorithm for distance between elements"
            ),
        )
        obj.addProperty(
            "App::PropertyBool",
            "DistributionReverse",
            "Design",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property", "Reverses direction of Distribution algorithm"
            ),
        ).DistributionReverse = _distributionReverse
        obj.Distribution = ["linear", "parabolic", "x³", "sinusoidal", "elliptic"]
        obj.Distribution = _distribution
        self.extract = extract
        self.doScaleXYZ = []
        self.doScaleXYZsum = [False, False, False]
        obj.Proxy = self  # the base rib stays visible (it used to be hidden: the first rib of a new wing was not seen)

    def onChanged(self, obj, prop):
        """Do something when a property has changed"""
        if obj.Document is None or obj.Document.Restoring or obj.Document.Transacting:
            # Properties are being loaded one by one (opening a file), or replayed one by one by
            # Undo / Redo: do not rebuild the ribs now. Creating or deleting objects in the
            # middle of a replay left a stray rib after Redo and corrupted the history (the
            # next Undo crashed FreeCAD): the document is restored as it was, nothing to rebuild.
            return
        if getattr(self, "_deleting", False) or getattr(self, "_suspended", False):
            return  # the panel is being removed / converted: no rebuild
        if prop == "RibThickness":
            self._applyRibThickness(obj)  # no rebuild: only the thickness of its ribs
            return
        FreeCAD.Console.PrintMessage(
            "******* onChanged routine *********************\n"
            + " Change property: "
            + str(prop)
            + "\n"
        )
        if (
            prop in ("Path", "LeadingEdge", "TrailingEdge") and self._missingSketch(obj)
        ) or (
            # fewer curves than the two: a sketch is being deleted (prepareDelete
            # empties the list on purpose and relies on the rebuild below to take
            # the ribs out)
            prop == "Hullcurves"
            and int(getattr(obj, "Segment", -1)) >= 0
            and len(obj.Hullcurves) < 2
            and not getattr(self, "_unlinking", False)
        ):
            # A sketch of the wing is being deleted (FreeCAD is breaking the link):
            # rebuilding the ribs now would remove objects in the middle of a removal
            # and crash FreeCAD. Nothing to do until the sketches are rebuilt
            # (menu "Rebuild wing path and edges").
            return
        if prop == "Base" and self._missingBase(obj):
            return  # the root rib is being deleted: execute says what to do
        if self._syncRibCount(obj, prop) and prop == "IntermediateRibs":
            return  # Items was changed: its own onChanged rebuilds the ribs
        if prop == "RootRibShared" and hasattr(obj, "PreviousPanel"):
            self._applyRootSharing(obj)
            return
        proplist = [
            "Base",
            "Hullcurves",
            "Axis",
            "Items",
            "OffsetStart",
            "OffsetEnd",
            "Twist",
            "Surface",
            "Solid",
            "LeadingEdge",
            "TrailingEdge",
            "DistributionReverse",
            "Distribution",
        ]  # ,"Ribs"

        for p in proplist:
            if not hasattr(obj, p):
                return

        if prop == "Segment":
            if getattr(self, "_segmentBuilt", None) != int(obj.Segment):
                if len(obj.Ribs) > 0:
                    self.deleteAllRib(obj)
                self.execute(obj, False)
            return

        if prop in proplist:
            # Any change of the panel geometry (hull curves, axis, offsets,
            # number of items, twist...) rebuilds the ribs from scratch so
            # they always match the panel parameters. Manual edits made on
            # the generated ribs are therefore not kept.
            print("Delete and recreate all Ribs")
            if len(obj.Ribs) > 0:
                self.deleteAllRib(
                    obj,
                    reuse_intermediate=prop in ("Items", "Distribution", "DistributionReverse"),
                )
            self.execute(obj, False)

    def createRib(self, obj, chord, posvec, direction, rotaxis, angle):
        # basebbox = obj.RootRib.Shape.BoundBox,basepl = obj.RootRib.Placement, print("Create Rib new release")

        FreeCAD.Console.PrintMessage("------------ createRib ------------\n")
        # if not bbox:
        #      FreeCAD.Console.PrintMessage("------------ not bbox ------------\n")
        #          return None
        _rib = obj.Document.addObject("Part::FeaturePython", "Rib")  # the panel's document, not the active one: a link cannot cross documents
        # calcul du facteur d'échelle de la nervure
        # x,y,z,scalex,scaley,scalez=scaleByBoundbox2(obj.Base.Shape, bbox, self.doScaleXYZsum )
        # (obj,_profil,_nacagene,_nacaNbrPoint,_chord,_x,_y,_z,_xrot,_yrot,_zrot,_thickness=0,_useSpline = True,_finite_TE = False,_splitSpline = False)
        # (self, obj,_profil,_nacagene,_nacaNbrPoint,_chord,_x,_y,_z,_xrot,_yrot,_zrot,_rot=0,_thickness=0,_useSpline = True,_finite_TE = False,_splitSpline = False)

        # FreeCAD.Console.PrintMessage("------------ createRib.posvec:"+str(posvec)+ " ------------\n")
        # FreeCAD.Console.PrintMessage("------------ createRib.rotaxis:"+str(rotaxis)+ " ------------\n")
        # FreeCAD.Console.PrintMessage("------------ createRib.angle"+str(angle)+ " ------------\n")
        # FreeCAD.Console.PrintMessage("------------ createRib.scalex"+str(scalex)+ " ------------\n")
        # FreeCAD.Console.PrintMessage("------------ createRib.scaley"+str(scaley)+ " ------------\n")
        # FreeCAD.Console.PrintMessage("------------ createRib.scalez"+str(scalez)+ " ------------\n")

        if obj.Base.NacaProfil == "":
            WingRib(
                _rib,
                obj.Base.RibProfil,
                "",
                obj.Base.NacaNbrPoint,
                chord,
                posvec.x,
                posvec.y,
                posvec.z,
                rotaxis.x,
                rotaxis.y,
                rotaxis.z,  # obj.Base.Placement.Rotation.Axis.x,obj.Base.Placement.Rotation.Axis.y, obj.Base.Placement.Rotation.Axis.z,
                angle,  # math.degrees(obj.Base.Placement.Rotation.Angle),
                0,
                obj.Base.useSpline,
                obj.Base.finite_TE,
                obj.Base.splitSpline,
            )

        else:
            # a NACA rib: the code is ``NacaProfil``; ``RibProfil`` of a root rib made by a script can be empty (and the
            # new rib would then have no profile at all and an invalid shape): forward the code
            WingRib(
                _rib,
                obj.Base.NacaProfil,
                True,
                obj.Base.NacaNbrPoint,
                chord,
                posvec.x,
                posvec.y,
                posvec.z,
                rotaxis.x,
                rotaxis.y,
                rotaxis.z,  # obj.Base.Placement.Rotation.Axis.x,obj.Base.Placement.Rotation.Axis.y, obj.Base.Placement.Rotation.Axis.z,
                angle,  # math.degrees(obj.Base.Placement.Rotation.Angle),
                0,
                obj.Base.useSpline,
                obj.Base.finite_TE,
                obj.Base.splitSpline,
            )
            # obj.addProperty("App::PropertyString","NacaProfil","NacaProfil",QtCore.QT_TRANSLATE_NOOP("App::Property","Naca Profil")).NacaProfil=""

        if _rib.ViewObject is not None:
            ViewProviderWingRib(_rib.ViewObject)
        return _rib

    # ---- chained panels: the root rib is the tip rib of the previous panel,
    # shared, or a rib of its own --------------------------------------------

    def addChainProperties(self, obj, previous_panel):
        """Make ``obj`` the panel that follows ``previous_panel`` (its root rib
        is the previous tip rib, shared, until ``RootRibShared`` is cleared)."""
        obj.addProperty(
            "App::PropertyLink",
            "PreviousPanel",
            "WingPanel",
            "Panel this one continues: its tip rib is this panel's root rib",
        ).PreviousPanel = previous_panel
        obj.addProperty(
            "App::PropertyLink",
            "OwnRootRib",
            "WingPanel",
            "Root rib of this panel when it is not shared with the previous one",
        )
        obj.addProperty(
            "App::PropertyBool",
            "RootRibShared",
            "WingPanel",
            "Root rib is the tip rib of the previous panel (same rib). Clear it to "
            "give this panel a root rib of its own, to edit separately",
        ).RootRibShared = True

    def _applyRootSharing(self, obj):
        """React to ``RootRibShared`` being switched."""
        previous = obj.PreviousPanel
        if previous is None or not previous.Ribs:
            return
        tip = previous.Ribs[-1]
        if obj.RootRibShared:
            obj.OwnRootRib = None
            obj.Base = tip  # rebuilds the ribs; the own root rib is removed with them
        else:
            rotation = tip.Placement.Rotation
            own = self.createRib(
                obj,  # profile and options come from obj.Base: still the shared tip
                float(tip.Chord),
                tip.Placement.Base,
                None,
                rotation.Axis,
                math.degrees(rotation.Angle),
            )
            own.Label = "WingRootRib%s" % obj.Name.replace("WingPanel", "")
            own.recompute()
            obj.OwnRootRib = own
            obj.Base = own  # rebuilds the ribs; the first one is this rib

    def _sharedWithOtherPanel(self, obj, rib):
        """True if another panel uses ``rib`` (as its Base or among its ribs)."""
        return any(
            other is not obj
            and "Hullcurves" in other.PropertiesList
            and (
                getattr(other, "Base", None) is rib
                or rib in (getattr(other, "Ribs", None) or [])
            )
            for other in rib.InList
        )

    @staticmethod
    def _missingBase(obj):
        """True if the panel is a current-format one (it has ``Ribs``) whose ``Base`` (the root
        rib it is built from) points at nothing: the rib was deleted. FreeCAD empties the link
        while it removes the rib."""
        return "Ribs" in obj.PropertiesList and "Base" in obj.PropertiesList and obj.Base is None

    @staticmethod
    def _missingSketch(obj):
        """True if the panel has its path / leading edge / trailing edge properties
        but one of them points at nothing (the sketch was deleted). False while the
        properties are still being created."""
        names = ("Path", "LeadingEdge", "TrailingEdge")
        if not all(n in obj.PropertiesList for n in names):
            return False
        if any(getattr(obj, n) is None for n in names):
            return True
        # FreeCAD empties the list link before the single ones while it deletes a sketch
        hulls = getattr(obj, "Hullcurves", None)
        return int(getattr(obj, "Segment", -1)) >= 0 and hulls is not None and len(hulls) < 2

    @staticmethod
    def prepareDelete(obj):
        """Unlink what would make FreeCAD crash when this panel is removed.

        FreeCAD 26.3 can segfault in ``Document.removeObject`` (``breakLinks``)
        when the object has the same target in a link *list* and in a single
        link property (here ``Hullcurves`` and ``LeadingEdge``/``TrailingEdge``).
        The hull curves are rebuilt from those links anyway, so emptying the
        list before the removal is harmless. Called by the view provider's
        ``onDelete``.
        """
        if "Hullcurves" in obj.PropertiesList:
            proxy = getattr(obj, "Proxy", None)
            if proxy is not None:
                proxy._unlinking = True
            try:
                obj.Hullcurves = []
            finally:
                if proxy is not None:
                    proxy._unlinking = False

    @staticmethod
    def _wingOf(obj):
        """The wing that lists ``obj`` among its panels, or None."""
        return next(
            (
                w
                for w in obj.InList
                if obj in (getattr(w, "WingPanels", None) or [])
            ),
            None,
        )

    def prepareRemoval(self, obj):
        """Get ``obj`` ready to be removed from the document; False = refuse.

        Called by the view provider's ``onDelete``. A panel that reads a segment
        of the wing's sketches: from the tip, its segment is
        removed from the leading edge, trailing edge and path sketches (unless
        it is the only one) and the ribs only it uses are deleted; the tip rib of
        the previous panel stays. A panel that is not the tip one is merged into
        the next panel, which absorbs its span (``panelSplit.mergePanelIntoNext``).
        Always unlinks what would crash FreeCAD (see ``prepareDelete``).
        """
        wing = self._wingOf(obj)
        segment = int(getattr(obj, "Segment", -1))
        if wing is not None and segment >= 0 and obj is not wing.WingPanels[-1]:
            # a panel in the middle (or the first): the next panel absorbs its span
            from .panelSplit import SplitError, mergePanelIntoNext

            try:
                absorbed_by = mergePanelIntoNext(obj)
            except SplitError as exc:
                FreeCAD.Console.PrintError("%s: not removed: %s\n" % (obj.Label, exc))
                return False
            FreeCAD.Console.PrintMessage(
                "%s removed: %s now covers its span\n" % (obj.Label, absorbed_by.Label)
            )
            self._deleting = True
            self.prepareDelete(obj)
            return True
        self._deleting = True  # no rebuild while the links are taken apart
        if segment >= 0 and wing is not None:
            own = [r for r in obj.Ribs if not self._sharedWithOtherPanel(obj, r)]
            previous = next((p for p in wing.WingPanels if p is not obj), None)
            for sketch in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch):
                self._removeSegment(sketch, segment, wing)
            obj.Ribs = []
            if getattr(obj, "OwnRootRib", None) is not None:
                obj.OwnRootRib = None
            if own and own[0] is obj.Base and previous is not None and previous.Ribs:
                obj.Base = previous.Ribs[-1]  # do not keep a link to a rib we delete
            doc = obj.Document
            for rib in own:
                if rib is not obj.Base:
                    doc.removeObject(rib.Name)
        self.prepareDelete(obj)
        return True

    @staticmethod
    def _removeSegment(sketch, index, wing):
        """Remove segment ``index`` of the polyline ``sketch``, except the last one left."""
        root = wing.RootRib.Placement.Base if getattr(wing, "RootRib", None) else None
        edges = orientedSegments(sketch.Shape, root)
        if len(edges) <= 1 or index >= len(edges):
            return
        edge = edges[index]
        middle = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
        for geo_index, geo in enumerate(sketch.Geometry):
            shape = geo.toShape()
            shape.Placement = sketch.Placement.multiply(shape.Placement)
            if shape.distToShape(Part.Vertex(middle))[0] < 1e-6:
                sketch.delGeometry(geo_index)
                sketch.recompute()
                return

    def deleteAllRib(self, obj, reuse_intermediate=False):
        """Delete the ribs of the panel (those shared with another panel are kept).

        ``reuse_intermediate``: the ribs strictly between the root and the tip
        rib are kept as well and offered back to ``_createRibs`` (used when only
        their number or spacing changes, so they stay the same objects)."""
        doc = obj.Document
        kept = []
        spare = []
        tip = None
        ribs = list(obj.Ribs)
        for index, rib in enumerate(ribs):
            if rib is obj.Base:  # the root rib may be the Base itself
                continue
            if self._sharedWithOtherPanel(obj, rib):
                kept.append(rib)  # tip rib shared with the next / root with the previous
                continue
            if reuse_intermediate and index > 0:
                if index == len(ribs) - 1:
                    tip = rib  # the tip rib, when it is not shared
                else:
                    spare.append(rib)  # intermediate ribs
                continue
            doc.removeObject(rib.Name)
        obj.Ribs = []
        # offered back to _createRibs, which reuses them where they still fit
        self._keptRibs = kept
        self._spareRibs = spare
        self._spareTip = tip

    @staticmethod
    def _ownedElsewhere(obj, rib):
        """True if ``rib`` is this panel's Base and a rib of another panel: the
        tip rib of the previous panel, which that panel moves."""
        return rib is obj.Base and any(
            other is not obj and "Hullcurves" in other.PropertiesList
            and rib in (getattr(other, "Ribs", None) or [])
            for other in rib.InList
        )

    @staticmethod
    def _skinSection(rib):
        """What a panel lofts through for one rib: its profile. A rib that structure elements
        cut (holes, notches open onto the surface) is not the profile any more, and a rib with a
        thickness is a solid the loft cannot go through: the skin goes through the uncut profile,
        so it keeps its shape and the loft stays fast."""
        if getattr(rib, "Cutouts", None) or float(getattr(rib, "Thickness", 0.0)) != 0.0:
            from freecad.AirPlaneDesign.modules.airPlaneRib.ribObject import profileFace

            try:
                face, _coords = profileFace(rib)  # in the rib's own frame, like the rib's face before its placement
                face = face.copy()
                face.Placement = rib.Placement
                return face
            except Exception:  # nosec B110
                pass  # fall back to the rib itself
        return rib.Shape

    def wingpshape(self, obj):
        a = []
        for i in obj.Ribs:
            a.append(self._skinSection(i))

        shape = makeSurfaceSolid(a, bool(getattr(obj, "Solid", False)))
        if shape is not None and getattr(obj, "ControlSurfaces", None):
            from freecad.AirPlaneDesign.modules.airPlaneStructure.controlSurface import cutSkin

            shape = cutSkin(obj, shape)
        obj.Shape = shape

    def makeRibs(self, obj, update):
        """Create the panel ribs (or keep the existing ones) and the panel shape."""
        if update:
            # the ribs follow the leading edge, trailing edge and path curves
            ribs = self._updateRibs(obj)
        else:
            FreeCAD.Console.PrintMessage(
                "MakeRibs: create %d ribs, %d hull curves\n"
                % (int(obj.Items), len(obj.Hullcurves))
            )
            ribs = self._createRibs(obj)

        if len(ribs) > 1:
            FreeCAD.Console.PrintMessage(
                "     Number of rib created : " + str(len(ribs)) + "\n"
            )
            if not update:
                obj.Ribs = ribs  # before the loft, which reads obj.Ribs
                self._applyRibThickness(obj)
                self._adoptInFrame(obj)
            self._blendProfiles(obj, ribs)
            self.wingpshape(obj)

    def _adoptInFrame(self, obj):
        """The ribs just created belong to the frame of the wing, if it has one (roadmap 8.0.1c)."""
        from .wingFrame import frameOf, syncFrame

        wing = self._wingOf(obj)
        if wing is not None and frameOf(wing) is not None:
            syncFrame(wing)

    def _blendProfiles(self, obj, ribs):
        """Make every intermediate rib follow the profile of the root rib and of the tip rib.

        A rib between them gets links to both and its position between them (``BlendFraction``,
        the same fraction as its station along the panel, so it follows ``Distribution``): its
        profile is then blended between theirs, and stays exactly the profile of the panel when the
        two ends are the same airfoil. Because the links are always there, editing the profile of
        the root or of the tip rib reshapes the ribs between them at the next recompute.

        Only panels of the single-sketch wings (``Segment`` >= 0): the ribs of older documents are
        left as they were. A value is written only when it changes (an unchanged write would touch
        the rib and the document would never settle)."""
        if int(getattr(obj, "Segment", -1)) < 0 or len(ribs) < 3:
            return
        root, tip = ribs[0], ribs[-1]
        for index in range(1, len(ribs) - 1):
            rib = ribs[index]
            if "BlendRoot" not in rib.PropertiesList:
                continue
            fraction = round(self._ribFraction(obj, index), 9)
            changed = False
            if rib.BlendRoot is not root:
                rib.BlendRoot = root
                changed = True
            if rib.BlendTip is not tip:
                rib.BlendTip = tip
                changed = True
            if abs(float(rib.BlendFraction) - fraction) > 1e-9:
                rib.BlendFraction = fraction
                changed = True
            if changed:
                rib.recompute()

    @staticmethod
    def _ribPathLength(obj, index, length):
        """Distance along a curve of ``length`` of rib number ``index``.

        Every rib sits at the same *fraction* of each curve (path and leading
        edge), between OffsetStart and ``length - OffsetEnd``: the curves have
        different lengths (dihedral, sweep), so one absolute distance cannot
        be shared by both.
        """
        plen = obj.OffsetStart
        if obj.Items > 1:
            plen += (
                (length - obj.OffsetStart - obj.OffsetEnd)
                * WingPanel._ribFraction(obj, index)
            )
        return plen

    @staticmethod
    def _ribFraction(obj, index):
        """Fraction (0 at the root rib, 1 at the tip rib) of rib ``index``.

        ``linear`` is the plain even spacing. The other distributions are
        normalised so that they always run from 0 to 1 whatever the direction
        of the underlying function; ``DistributionReverse`` mirrors them
        (the ribs gather at the other end).
        """
        x = index / (float(obj.Items) - 1)
        mode = str(getattr(obj, "Distribution", "linear"))
        if mode == "linear":
            return x

        def norm(t):
            d0, d1 = distribute(0.0, mode), distribute(1.0, mode)
            return (distribute(t, mode) - d0) / (d1 - d0)

        if getattr(obj, "DistributionReverse", False):
            return 1.0 - norm(1.0 - x)
        return norm(x)

    @staticmethod
    def _addIntermediateRibs(obj, items):
        """``IntermediateRibs``: ribs between the root rib and the tip rib of the
        panel. ``Items`` (all the ribs, root and tip included) follows it."""
        obj.addProperty(
            "App::PropertyIntegerConstraint",
            "IntermediateRibs",
            "Design",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property",
                "Number of ribs between the root rib and the tip rib of this panel "
                "(Items = this + 2)",
            ),
        ).IntermediateRibs = (max(0, int(round(float(items))) - 2), 0, 200, 1)

    @staticmethod
    def _addMinTipChord(obj):
        """``MinTipChord``: floor of the rib chords, so a tip that closes to a
        point (an elliptic edge ends with a chord of 0) keeps a usable rib."""
        obj.addProperty(
            "App::PropertyLength",
            "MinTipChord",
            "Design",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property",
                "Smallest chord of a rib of this panel (0 = automatic: 1 % of the "
                "root chord of the wing, at least 1 mm)",
            ),
        ).MinTipChord = 0

    @staticmethod
    def _addRibThickness(obj, value=0.0):
        """``RibThickness``: the thickness of the ribs of THIS panel (mm, 0 = flat profiles). It is set per panel, never for the
        whole wing, and it is applied again every time the ribs are rebuilt (they used to come back flat)."""
        obj.addProperty(
            "App::PropertyLength",
            "RibThickness",
            "Design",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property",
                "Thickness of the ribs of this panel, mm (0 = flat profiles). The junction rib shared with the previous panel keeps the thickness of the previous panel",
            ),
        ).RibThickness = value

    def _previousOf(self, obj):
        """The panel before ``obj`` in its wing (None for the first one)."""
        previous = getattr(obj, "PreviousPanel", None) if "PreviousPanel" in obj.PropertiesList else None
        if previous is None:
            wing = self._wingOf(obj)
            panels = list(wing.WingPanels) if wing is not None else []
            if obj in panels and panels.index(obj) > 0:
                previous = panels[panels.index(obj) - 1]
        return previous

    def ownedRibs(self, obj):
        """The ribs whose thickness is the ``RibThickness`` of ``obj``: all of its ribs, except its root rib when it is the
        tip rib of the previous panel (that rib belongs to the panel that comes first, from the root)."""
        ribs = list(obj.Ribs)
        previous = self._previousOf(obj)
        if previous is not None and ribs and "Ribs" in previous.PropertiesList and previous.Ribs and ribs[0] is previous.Ribs[-1]:
            ribs = ribs[1:]
        return ribs

    def _applyRibThickness(self, obj):
        """Give the ribs of the panel their thickness (written only when it changes)."""
        if "RibThickness" not in obj.PropertiesList:
            return
        value = float(obj.RibThickness)
        for rib in self.ownedRibs(obj):
            try:
                if abs(float(rib.Thickness) - value) > 1e-9:
                    rib.Thickness = value
            except ReferenceError:
                pass  # a rib that is being deleted

    @staticmethod
    def _addRootIncidence(obj):
        """``RootIncidence``: angle (degrees, nose up) of the root rib of the wing, read by the FIRST panel only (the
        next ones start from the tip twist of the previous panel, so a junction rib has one angle). Twists are
        absolute angles: the washout of the wing is ``TipTwist`` minus this incidence."""
        obj.addProperty(
            "App::PropertyAngle",
            "RootIncidence",
            "Design",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property",
                "Incidence of the root rib of the wing, degrees, nose up (first panel only)",
            ),
        ).RootIncidence = 0

    def _minChord(self, obj, chords):
        """Chord floor in mm: ``MinTipChord``, or 1 % of the root chord of the
        wing (at least 1 mm) when it is 0. Taken from the wing and not from this
        panel so that two panels sharing a junction rib agree on it."""
        value = float(obj.MinTipChord) if "MinTipChord" in obj.PropertiesList else 0.0
        if value > 0:
            return value
        wing = self._wingOf(obj)
        root = getattr(getattr(wing, "RootRib", None), "Chord", None)
        reference = float(root) if root is not None else (max(chords) if chords else 0.0)
        return max(1.0, 0.01 * reference)

    def _syncRibCount(self, obj, prop):
        """Keep ``IntermediateRibs`` and ``Items`` consistent; True if ``prop``
        was one of them (the rebuild is then done by the ``Items`` change)."""
        if prop not in ("IntermediateRibs", "Items") or "IntermediateRibs" not in obj.PropertiesList:
            return False
        if getattr(self, "_syncing", False):
            return True
        self._syncing = True
        try:
            if prop == "IntermediateRibs":
                wanted = int(obj.IntermediateRibs) + 2
                if int(round(float(obj.Items))) != wanted:
                    obj.Items = wanted  # this triggers the rebuild
            else:
                wanted = max(0, int(round(float(obj.Items))) - 2)
                if int(obj.IntermediateRibs) != wanted:
                    obj.IntermediateRibs = wanted
        finally:
            self._syncing = False
        return prop == "IntermediateRibs"

    def onDocumentRestored(self, obj):
        """Add properties introduced after the first release to old documents."""
        if "MinTipChord" not in obj.PropertiesList and "Items" in obj.PropertiesList:
            self._addMinTipChord(obj)
        if "RootIncidence" not in obj.PropertiesList and "Items" in obj.PropertiesList:
            self._addRootIncidence(obj)
        if "RibThickness" not in obj.PropertiesList and "Items" in obj.PropertiesList:
            # a panel saved before the thickness was set per panel: it starts from the thickness its ribs have, nothing changes
            self._suspended = True
            try:
                self._addRibThickness(obj)
                owned = self.ownedRibs(obj) if "Ribs" in obj.PropertiesList else []
                first = next((float(r.Thickness) for r in owned if float(getattr(r, "Thickness", 0.0)) != 0.0), 0.0)
                if "RibThickness" in obj.PropertiesList:
                    obj.RibThickness = first
            finally:
                self._suspended = False
        if "IntermediateRibs" not in obj.PropertiesList and "Items" in obj.PropertiesList:
            self._addIntermediateRibs(obj, obj.Items)
        if "Segment" not in obj.PropertiesList:
            obj.addProperty(
                "App::PropertyInteger",
                "Segment",
                "WingPanel",
                "Segment of the leading-edge, trailing-edge and path sketches that "
                "this panel uses (-1: those sketches hold this panel only)",
            ).Segment = -1

    @staticmethod
    def _wingRootPoint(obj):
        """Root of the wing this panel belongs to (to orient the polylines)."""
        for wing in obj.InList:
            root = getattr(wing, "RootRib", None)
            if root is not None and obj in (getattr(wing, "WingPanels", None) or []):
                return root.Placement.Base
        return None

    @staticmethod
    def _segment(sketch, index, root, what):
        """Edge number ``index`` of the polyline held by ``sketch``."""
        edges = orientedSegments(sketch.Shape, root)
        if index >= len(edges):
            raise RuntimeError(
                "%s has %d segment(s): segment %d of the %s is missing"
                % (sketch.Label, len(edges), index, what)
            )
        return edges[index]

    def _ribNormal(self, obj):
        """Normal of the rib plane: the one stored in ``Axis`` when the panel
        was set up (the Base rib itself may be moved and rotated later)."""
        normal = FreeCAD.Vector(obj.Axis)
        if normal.Length < 1e-9:
            normal = getNormal(obj.Base)
        return normal

    def _ribPlan(self, obj):
        """Where every rib goes, from the current path / leading / trailing edge.

        Returns one ``(chord, position, direction, rotaxis, angle)`` per rib.
        """
        segment = int(getattr(obj, "Segment", -1))
        path_segments = []
        if segment >= 0:
            # the sketches hold the whole wing: this panel is segment ``segment``
            root = self._wingRootPoint(obj)
            path_segments = orientedSegments(obj.Path.Shape, root)
            edges = [self._segment(obj.Path, segment, root, "path")]
            leadingedge = self._segment(obj.LeadingEdge, segment, root, "leading edge")
            self._checkSegmentCounts(obj, root, len(path_segments))
        else:
            edges = Part.__sortEdges__(obj.Path.Shape.Edges)
            leadingedge = Part.__sortEdges__(obj.LeadingEdge.Shape.Edges)[0]
        self._segmentBuilt = segment
        normal = self._ribNormal(obj)

        items = int(obj.Items)
        plan = []
        for n in range(0, items):
            plen_le = min(
                self._ribPathLength(obj, n, leadingedge.Length), leadingedge.Length
            )
            for edge in edges:
                plen = min(self._ribPathLength(obj, n, edge.Length), edge.Length)
                direction = None
                if path_segments and items > 1:
                    # a junction rib belongs to two panels: both must give it the
                    # same orientation, the bisector of the two path tangents
                    if n == 0 and segment > 0:
                        direction = self._bisector(path_segments[segment - 1], edge, False)
                    elif n == items - 1 and segment < len(path_segments) - 1:
                        direction = self._bisector(edge, path_segments[segment + 1], True)
                target = self._ribTarget(
                    obj, edge, leadingedge, plen, plen_le, normal, direction
                )
                if target:
                    if segment >= 0:
                        target = self._twisted(obj, target, self._ribFraction(obj, n) if items > 1 else 0.0)
                    plan.append(target)
        if segment >= 0 and plan:
            floor = self._minChord(obj, [t[0] for t in plan])
            plan = [(max(t[0], floor),) + tuple(t[1:]) for t in plan]
        return plan

    def _rootTwist(self, obj):
        """Twist (degrees) at the root rib of the panel: the tip twist of the
        previous panel, so that a shared junction rib has one twist for both
        panels; for the first panel, its ``RootIncidence`` (0 by default)."""
        previous = self._previousOf(obj)
        if previous is None:
            return float(obj.RootIncidence) if "RootIncidence" in obj.PropertiesList else 0.0
        if "TipTwist" not in previous.PropertiesList:
            return 0.0
        return float(previous.TipTwist)

    def _twisted(self, obj, target, fraction):
        """``target`` (chord, position, direction, rotaxis, angle) with the twist of
        its station: from the root twist to ``TipTwist`` along the panel, an
        absolute angle in degrees, positive = nose up, about the rib's own span
        axis (the rib origin is the nose). Nothing changes while both are 0."""
        if "TipTwist" not in obj.PropertiesList:
            return target
        tip = float(obj.TipTwist)
        root = self._rootTwist(obj)
        if abs(tip) < 1e-9 and abs(root) < 1e-9:
            return target
        twist = root + (tip - root) * fraction
        chord, position, direction, rotaxis, angle = target
        rotation = FreeCAD.Rotation(rotaxis, angle).multiply(
            FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), twist)
        )
        return chord, position, direction, FreeCAD.Vector(rotation.Axis), math.degrees(rotation.Angle)

    @staticmethod
    def _bisector(before, after, forward):
        """Mean direction of the path at the junction of two consecutive segments
        (end tangent of ``before`` and start tangent of ``after``), or the plain
        tangent when they are opposite. ``forward``: the rib is at the end of
        ``before`` (else at the start of ``after``): only used for the fallback."""
        t_before = FreeCAD.Vector(before.tangentAt(before.LastParameter)).normalize()
        t_after = FreeCAD.Vector(after.tangentAt(after.FirstParameter)).normalize()
        mean = t_before + t_after
        if mean.Length < 1e-6:
            return t_before if forward else t_after
        return mean.normalize()

    def _checkSegmentCounts(self, obj, root, path_count):
        """Warn once if the three sketches do not have the same number of segments."""
        counts = {
            "path": path_count,
            "leading edge": len(orientedSegments(obj.LeadingEdge.Shape, root)),
            "trailing edge": len(orientedSegments(obj.TrailingEdge.Shape, root)),
        }
        if len(set(counts.values())) > 1 and getattr(self, "_warnedCounts", None) != counts:
            self._warnedCounts = counts
            FreeCAD.Console.PrintWarning(
                "%s: the path, leading edge and trailing edge sketches do not have "
                "the same number of segments (%s): one segment per panel is expected "
                "(menu \"Rebuild wing path and edges\" fixes it)\n"
                % (obj.Label, ", ".join("%s %d" % kv for kv in counts.items()))
            )

    def _createRibs(self, obj):
        """Create one rib per planned position; returns the list of ribs."""
        ribs = []
        # ribs that may serve as one of the new ones, each once: the Base (root
        # rib of a new wing, or tip rib of the previous panel) and the shared
        # tip rib kept when the ribs were deleted
        reusable = [obj.Base] + list(getattr(self, "_keptRibs", []))
        spare = list(getattr(self, "_spareRibs", []))  # intermediate ribs of the last build
        tip_spare = getattr(self, "_spareTip", None)
        self._spareTip = None
        self._keptRibs = []
        self._spareRibs = []
        plan = self._ribPlan(obj)
        wing = self._wingOf(obj)
        order = list(wing.WingPanels) if wing is not None else []

        def starts_after(other):
            """``other`` comes after this panel in the wing (or order unknown)."""
            return not order or (
                other in order and obj in order and order.index(other) > order.index(obj)
            )

        chain_tip = next(
            (
                r
                for r in reusable[1:]
                if any(
                    other is not obj and getattr(other, "Base", None) is r and starts_after(other)
                    for other in r.InList
                )
            ),
            None,
        )  # tip rib the next panel starts from
        for index, (chord, position, direction, rotaxis, angle) in enumerate(plan):
            same = next(
                (
                    r
                    for r in reusable
                    if r is not None
                    and self._sameRib(r, chord, position, rotaxis, angle)
                ),
                None,
            )
            if same is not None:
                # the rib would duplicate an existing one exactly: use it
                ribs.append(same)
                reusable.remove(same)
                continue
            if index == len(plan) - 1 and chain_tip is not None and chain_tip in reusable:
                # the next panel starts from this tip rib: keep it, move it
                self._placeRib(chain_tip, chord, position, rotaxis, angle, wing)
                ribs.append(chain_tip)
                reusable.remove(chain_tip)
                continue
            if index == len(plan) - 1 and tip_spare is not None:
                self._placeRib(tip_spare, chord, position, rotaxis, angle, wing)
                ribs.append(tip_spare)  # the tip rib of the previous build
                tip_spare = None
                continue
            if spare and 0 < index < len(plan) - 1:
                rib = spare.pop(0)  # an intermediate rib of the previous build
                self._placeRib(rib, chord, position, rotaxis, angle, wing)
                ribs.append(rib)
                continue
            rib = self.createRib(obj, chord, position, direction, rotaxis, angle)
            # The panel shape is lofted from the ribs' shapes right after
            # this: a rib created during a recompute has no shape yet.
            self._syncStructure(wing, rib)
            rib.recompute()
            ribs.append(rib)
        for extra in spare + ([tip_spare] if tip_spare is not None else []):  # no longer needed
            obj.Document.removeObject(extra.Name)
        for number, rib in enumerate(ribs[1:-1], 1):
            label = "%s rib %d" % (obj.Label, number)
            if rib.Label != label and not self._sharedWithOtherPanel(obj, rib):
                rib.Label = label
        return ribs

    def _updateRibs(self, obj):
        """Move and resize the existing ribs to follow the curves.

        Called on every recompute of the panel, i.e. when the leading edge,
        the trailing edge, the path or a panel property changed. A rib is only
        written when its value changes (writing the same value would touch it
        and the document would never settle).
        """
        ribs = list(obj.Ribs)
        plan = self._ribPlan(obj)
        if len(plan) != len(ribs):
            FreeCAD.Console.PrintWarning(
                "%s: %d ribs for %d positions, not repositioned (change Items "
                "or the curves to rebuild them)\n" % (obj.Label, len(ribs), len(plan))
            )
            return ribs
        wing = self._wingOf(obj)
        for rib, (chord, position, _direction, rotaxis, angle) in zip(ribs, plan):
            if self._ownedElsewhere(obj, rib):
                continue  # tip rib of the previous panel: that panel moves it
            self._placeRib(rib, chord, position, rotaxis, angle, wing)
        return ribs

    @staticmethod
    def _syncStructure(wing, rib):
        if wing is not None and getattr(wing, "StructureElements", None):
            from freecad.AirPlaneDesign.modules.airPlaneStructure.structure import syncRib

            syncRib(wing, rib)

    @staticmethod
    def _placeRib(rib, chord, position, rotaxis, angle, wing=None):
        """Give ``rib`` this chord and placement, writing only what changes
        (writing the same value would touch it and the document would never
        settle); recomputes it so the loft reads the new shape."""
        placement = FreeCAD.Placement(position, FreeCAD.Rotation(rotaxis, angle))
        changed = False
        if abs(float(rib.Chord) - chord) > 1e-6:
            rib.Chord = chord
            changed = True
        if not rib.Placement.isSame(placement, 1e-6):
            rib.Placement = placement
            WingPanel._syncStructure(wing, rib)
            changed = True
        if changed:
            rib.recompute()

    @staticmethod
    def _sameRib(rib, chord, position, rotaxis, angle, tol=1e-3):
        """True if ``rib`` already has this chord, position and orientation."""
        placement = FreeCAD.Placement(
            position, FreeCAD.Rotation(rotaxis, angle)
        )
        return (
            abs(float(rib.Chord) - chord) <= tol
            and rib.Placement.Base.distanceToPoint(position) <= tol
            and rib.Placement.Rotation.isSame(placement.Rotation, 1e-6)
        )

    @staticmethod
    def _crossesPlane(shape, point, direction, tol=1e-6):
        """True if ``shape`` has points on both sides of the plane (point, direction)."""
        sides = [(v.Point - point).dot(direction) for v in shape.Vertexes]
        return min(sides) <= tol and max(sides) >= -tol

    @staticmethod
    def _extendedPoint(shape, point, direction):
        """Where the end of ``shape`` meets the plane (point, direction) when
        continued along its tangent: the curve stops before the rib station."""
        best = None  # (distance to the plane, end point, tangent)
        for edge in shape.Edges:
            for param in (edge.FirstParameter, edge.LastParameter):
                end = edge.valueAt(param)
                gap = (end - point).dot(direction)
                if best is None or abs(gap) < abs(best[0]):
                    best = (gap, end, edge.tangentAt(param))
        if best is None:
            raise ValueError("a curve with no edge does not reach the rib station and cannot be extended: check the sketches of the wing")
        gap, end, tangent = best
        slope = tangent.dot(direction)
        if abs(slope) < 1e-9:
            return end
        # tangentAt points along the parameter: flip it if it goes away from the plane
        return end - tangent * (gap / slope)

    def _stationBoundBox(self, obj, point, direction):
        """Bounding box of the points where the hull curves cross the rib plane
        (through ``point``, normal ``direction``): the chord is its X length.

        Computed here and not by CurvedShapes, which leaves out the axes along
        which a hull curve does not extend: a leading edge without sweep (x
        constant) then gave a chord of 0. If a hull curve stops before the
        station (e.g. the leading edge was lengthened and the trailing edge not
        yet), its end is continued along its tangent instead (with a warning).
        """
        size = 4 * max(h.Shape.BoundBox.DiagonalLength for h in obj.Hullcurves) + 1000
        plane = Part.Plane(point, direction).toShape(-size, size, -size, size)
        box = FreeCAD.BoundBox()
        for hull in obj.Hullcurves:
            points = [v.Point for v in hull.Shape.section(plane).Vertexes]
            if not points:
                FreeCAD.Console.PrintWarning(
                    "%s: %s stops before the rib station, extended along its end\n"
                    % (obj.Label, hull.Label)
                )
                points = [self._extendedPoint(hull.Shape, point, direction)]
            self._warnMultipleCrossings(obj, hull, points)
            for crossing in points:
                box.add(crossing)
        return box

    @staticmethod
    def _warnMultipleCrossings(obj, hull, points):
        """A leading / trailing edge must cross each rib plane once (it is a
        function of the span); several distinct crossings mean it doubles back
        and the chord is then ambiguous."""
        distinct = []
        for q in points:
            if all((q - other).Length > 1e-3 for other in distinct):
                distinct.append(q)
        if len(distinct) > 1:
            key = (hull.Name, len(distinct))
            warned = WingPanel._warned
            if key not in warned:
                warned.add(key)
                FreeCAD.Console.PrintWarning(
                    "%s: %s crosses a rib plane %d times (it doubles back along the "
                    "span): the chord of that rib is ambiguous\n"
                    % (obj.Label, hull.Label, len(distinct))
                )

    @staticmethod
    def _leadingEdgeAt(obj, span, near):
        """Point of the whole leading edge sketch at the span (Y) ``span``;
        ``near`` picks one when the leading edge crosses that span several times.
        Continued along its end if the leading edge stops before that span."""
        shape = obj.LeadingEdge.Shape
        point = FreeCAD.Vector(0, span, 0)
        size = 4 * shape.BoundBox.DiagonalLength + 1000
        plane = Part.Plane(point, FreeCAD.Vector(0, 1, 0)).toShape(-size, size, -size, size)
        crossings = [v.Point for v in shape.section(plane).Vertexes]
        if not crossings:
            return WingPanel._extendedPoint(shape, point, FreeCAD.Vector(0, 1, 0))
        return min(crossings, key=lambda q: (q - near).Length)

    def _ribTarget(
        self, obj, edge, leadingedge, plen, plen_le, normal, direction=None
    ):
        """Chord, position and orientation of the rib at distance ``plen`` of
        ``edge`` (and ``plen_le`` of the leading edge); None if the hull curves
        do not cross there. ``direction``: rib plane normal when it is not the
        tangent of ``edge`` (junction ribs)."""
        param = edge.getParameterByLength(plen)
        if direction is None:
            direction = edge.tangentAt(param)  # path direction
        posvec_path = edge.valueAt(param)
        posvec_leadingedge = leadingedge.valueAt(
            leadingedge.getParameterByLength(plen_le)
        )
        if int(getattr(obj, "Segment", -1)) >= 0:
            # The wing sits on its path: the rib is at the span (Y) and the height
            # (Z) of the path point; the leading edge only gives the X of the
            # nose at that span. (Taking Y from the leading edge instead left the
            # wing off the line as soon as the path was drawn with another Y
            # extent than the leading edge, e.g. a segment dragged up.)
            posvec_leadingedge = self._leadingEdgeAt(obj, posvec_path.y, posvec_leadingedge)
            posvecrib = FreeCAD.Vector(
                posvec_leadingedge.x, posvec_path.y, posvec_path.z
            )
            rotaxis = normal.cross(direction)
            angle = math.degrees(normal.getAngle(direction))
        else:
            rotaxis = normal.cross(direction)
            angle = math.degrees(normal.getAngle(direction))
            # rib origin: leading edge in X/Y, path in Z
            posvecrib = FreeCAD.Vector(
                posvec_leadingedge.x, posvec_leadingedge.y, posvec_path.z
            )

        bbox = self._stationBoundBox(obj, posvec_leadingedge, direction)
        if not bbox:
            FreeCAD.Console.PrintMessage("      Error : not bbox ------------\n")
            return None
        x, y, z, scalex, scaley, scalez = scaleByBoundbox2(
            obj.Base.Shape, bbox, self.doScaleXYZsum
        )
        return scalex, posvecrib, direction, rotaxis, angle

    def execute(self, prop, update=True):
        if getattr(self, "_deleting", False) or getattr(self, "_suspended", False):
            return  # the panel is being removed / the wing is being restructured
        if not hasattr(prop, "Ribs"):
            # Object saved by an old release whose WingPanel had another
            # property set (RootRib/TipRib...). Keep its stored shape.
            FreeCAD.Console.PrintWarning(
                "%s: legacy WingPanel format (no 'Ribs' property); "
                "keeping the stored shape, not recomputed.\n" % prop.Name
            )
            return
        if int(getattr(prop, "Segment", -1)) >= 0 and self._missingSketch(prop):
            # a sketch of the wing was deleted: keep the shape, say how to fix it
            FreeCAD.Console.PrintError(
                "%s: the path or an edge sketch of the wing is missing: use the menu "
                "\"Rebuild wing path and edges\" (Air Plane Design)\n" % prop.Label
            )
            return
        if self._missingBase(prop):
            FreeCAD.Console.PrintError(
                "%s: its root rib (Base) was deleted: undo the deletion (Ctrl+Z); the panel keeps "
                "its last shape until then\n" % prop.Label
            )
            return
        print("wingPanel : Execute function")

        FreeCAD.Console.PrintMessage("  update  : " + str(update) + "\n")

        if not (prop.Ribs):
            update = False
        else:
            update = True

        if prop.Base and prop.Axis == Vector(0.0, 0.0, 0.0):
            prop.Axis = getNormal(prop.Base)
            return

        self.doScaleXYZ = []
        self.doScaleXYZsum = [False, False, False]
        # Pour le bord d'attaque et le bord de fuite calcul de la BoundBox
        sumbbox = None
        for h in prop.Hullcurves:

            bbox = h.Shape.BoundBox

            if sumbbox is None:
                sumbbox = FreeCAD.BoundBox(bbox)
            else:
                sumbbox.add(bbox)
            doScale = [False, False, False]

            # Détermine les axes où il est nécessaire de faire une mise à l'échelle.
            if bbox.XLength > epsilon:
                doScale[0] = True

            if bbox.YLength > epsilon:
                doScale[1] = True

            if bbox.ZLength > epsilon:
                doScale[2] = True

            self.doScaleXYZ.append(doScale)

        if sumbbox is not None:
            if sumbbox.XLength > epsilon:
                self.doScaleXYZsum[0] = True

            if sumbbox.YLength > epsilon:
                self.doScaleXYZsum[1] = True

            if sumbbox.ZLength > epsilon:
                self.doScaleXYZsum[2] = True

        if (
            prop.Items > 0 and len(prop.Hullcurves) > 0
        ):  # and prop.RootRib and hasattr(prop.RootRib, "Shape")
            self.makeRibs(prop, update)
            return


# --------------------------END---------------------------------------
# Code from CurvedShapes workbench adapted for Airplanedesign.
# __author__ = "Christian Bergmann"
# __license__ = "LGPL 2.1"
#
# -----------------------------------------------------------------
