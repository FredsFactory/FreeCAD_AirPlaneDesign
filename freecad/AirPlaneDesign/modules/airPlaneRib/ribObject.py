#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.3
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
################################################

__title__ = "FreeCAD airPlaneRib - rib object"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"


# Import des modules FreeCAD avec autocomplétion
try:
    import FreeCAD
    import FreeCADGui
    import os
    import math
    from freecad.AirPlaneDesign.freecad_imports import App, Gui, Vector, Console
except ImportError:
    from freecad.AirPlaneDesign.freecad_imports import Vector
    import math

from PySide import QtCore
from freecad.AirPlaneDesign.core.blend import blend_profiles, same_profile
from freecad.AirPlaneDesign.paths import resolve_profile_path
from freecad.AirPlaneDesign.propertyutil import ensure_properties
from .airPlaneAirFoil import process
from .airPlaneAirFoilNaca import generateNaca


if FreeCAD.GuiUp:
    FreeCADGui.addLanguagePath(":/translations")


# Qt translation handling
def translate(context, text, disambig=None):
    return QtCore.QCoreApplication.translate(context, text, disambig)


APP_CONTEXT_PROPERTY = "App::Property"
APP_PROPERTY_BOOL = "App::PropertyBool"


def thicknessOffset(rib):
    """Start of the extrusion along the rib's local Y axis."""
    side = getattr(rib, "ThicknessSide", "+Y")
    return {"centered": -0.5, "-Y": -1.0}.get(side, 0.0) * float(rib.Thickness)


# A rib that stands between the root rib and the tip rib of a panel takes a profile blended between
# theirs (see ``blendedCoordinates``): the three links tell where it stands, ``Blended`` remembers
# that its coordinates come from the blend, so that they are read again from the profile when the
# two ends become the same airfoil.
BLEND_PROPERTIES = [
    ("App::PropertyLink", "BlendRoot", "Rib", QtCore.QT_TRANSLATE_NOOP("App::Property", "Root rib of the panel: this rib takes a profile blended between it and the tip rib")),
    ("App::PropertyLink", "BlendTip", "Rib", QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip rib of the panel: this rib takes a profile blended between the root rib and it")),
    ("App::PropertyFloat", "BlendFraction", "Rib", QtCore.QT_TRANSLATE_NOOP("App::Property", "Where this rib stands between the root rib (0) and the tip rib (1)"), 0.0),
    ("App::PropertyBool", "Blended", "Rib", QtCore.QT_TRANSLATE_NOOP("App::Property", "The coordinates of this rib come from the blend of two profiles"), False),
]


def blendedCoordinates(fp):
    """Unit-chord coordinates of ``fp`` blended between its ``BlendRoot`` and ``BlendTip`` ribs, or
    None when it is not blended: no links, an end without coordinates yet, the same airfoil at both
    ends (the rib then keeps its own profile, exactly), or a profile that cannot be blended."""
    if "BlendRoot" not in fp.PropertiesList:
        return None
    root, tip = fp.BlendRoot, fp.BlendTip
    if root is None or tip is None or root is fp or tip is fp:
        return None
    a = [(v.x, v.z) for v in root.Coordinates]
    b = [(v.x, v.z) for v in tip.Coordinates]
    if not a or not b or same_profile(a, b):
        return None
    try:
        mixed = blend_profiles(a, b, float(fp.BlendFraction))
    except ValueError:
        return None
    return [Vector(x, 0, z) for x, z in mixed]


def profileFace(fp, blended=None):
    """The uncut profile of a rib (a face in the wing's coordinates) and its coordinates, from
    its profile settings, chord and placement. The rib cuts structure elements out of this
    face; the skin of a panel is lofted through it, not through the cut rib.

    ``blended``: the blended coordinates of the rib (computed when not given): they replace its
    own profile."""
    if blended is None:
        blended = blendedCoordinates(fp)
    if blended:
        return process(
            fp.RibProfil, fp.Chord, fp.Placement.Base.x, fp.Placement.Base.y, fp.Placement.Base.z,
            fp.Placement.Rotation.Axis.x, fp.Placement.Rotation.Axis.y, fp.Placement.Rotation.Axis.z,
            math.degrees(fp.Placement.Rotation.Angle), fp.useSpline, fp.splitSpline, blended,
        )
    if fp.NacaProfil == "":
        return process(
            fp.RibProfil,
            fp.Chord,
            fp.Placement.Base.x,
            fp.Placement.Base.y,
            fp.Placement.Base.z,
            fp.Placement.Rotation.Axis.x,
            fp.Placement.Rotation.Axis.y,
            fp.Placement.Rotation.Axis.z,
            math.degrees(fp.Placement.Rotation.Angle),
            fp.useSpline,
            fp.splitSpline,
            fp.Coordinates,
        )
    return generateNaca(
        fp.NacaProfil,
        fp.NacaNbrPoint,
        fp.finite_TE,
        True,
        fp.Chord,
        fp.Placement.Base.x,
        fp.Placement.Base.y,
        fp.Placement.Base.z,
        fp.Placement.Rotation.Axis.x,
        fp.Placement.Rotation.Axis.y,
        fp.Placement.Rotation.Axis.z,
        math.degrees(fp.Placement.Rotation.Angle),
        fp.useSpline,
        fp.splitSpline,
    )


DEFAULT_RIB_THICKNESS = 3.0  # mm: the thickness of the ribs of a new panel, and of a row of the wizard without one (0 = flat profiles). The panel gives it to its ribs, root rib included, once they exist: a root rib thick from its creation is not recognised by its panel (it would make a copy)


class WingRib:

    def __init__(
        self,
        obj,
        _profil,
        _nacagene,
        _nacaNbrPoint,
        _chord=100,
        _x=0,
        _y=0,
        _z=0,
        _xrot=0,
        _yrot=0,
        _zrot=0,
        _rot=0,
        _thickness=0,
        _useSpline=True,
        _finite_TE=False,
        _splitSpline=False,
    ):
        """Rib properties"""
        obj.Proxy = self
        obj.addProperty(
            "App::PropertyFile",
            "RibProfil",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Profil type"),
        ).RibProfil = _profil
        if _nacagene:
            obj.addProperty(
                "App::PropertyString",
                "NacaProfil",
                "NacaProfil",
                QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Naca Profil"),
            ).NacaProfil = _profil
        else:
            obj.addProperty(
                "App::PropertyString",
                "NacaProfil",
                "NacaProfil",
                QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Naca Profil"),
            ).NacaProfil = ""

        obj.addProperty(
            "App::PropertyInteger",
            "NacaNbrPoint",
            "NacaProfil",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Naca Number of Points"),
        ).NacaNbrPoint = _nacaNbrPoint
        obj.addProperty(
            APP_PROPERTY_BOOL,
            "finite_TE",
            "NacaProfil",
            QtCore.QT_TRANSLATE_NOOP(
                APP_CONTEXT_PROPERTY, "Use a finite thickness at TE"
            ),
        ).finite_TE = _finite_TE
        obj.addProperty(
            APP_PROPERTY_BOOL,
            "useSpline",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "use Spline"),
        ).useSpline = _useSpline
        obj.addProperty(
            APP_PROPERTY_BOOL,
            "splitSpline",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(
                APP_CONTEXT_PROPERTY, "split spline in lower and upper side"
            ),
        ).splitSpline = _splitSpline
        obj.addProperty(
            "App::PropertyLength",
            "Chord",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Chord"),
        ).Chord = _chord
        obj.addProperty(
            "App::PropertyLength",
            "Thickness",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Thickness"),
        ).Thickness = _thickness
        obj.addProperty(
            "App::PropertyLinkList",
            "Cutouts",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(
                APP_CONTEXT_PROPERTY,
                "Structure elements (spar, wing key, comb...) that cut this rib",
            ),
        )
        obj.addProperty(
            "App::PropertyEnumeration",
            "ThicknessSide",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(
                APP_CONTEXT_PROPERTY, "Side of the rib plane the thickness is extruded to"
            ),
        )
        obj.ThicknessSide = ["+Y", "centered", "-Y"]
        obj.ThicknessSide = "+Y"
        obj.addProperty(
            "App::PropertyLength",
            "wingkey",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Wing Key (unused: see the WingKey structure element)"),
        )
        obj.addProperty(
            "App::PropertyVectorList",
            "Coordinates",
            "Rib",
            "Vector list that defines the airfoil's geometry",
        ).Coordinates = []
        ensure_properties(obj, BLEND_PROPERTIES)

        obj.Placement = FreeCAD.Placement(
            FreeCAD.Vector(_x, _y, _z),
            FreeCAD.Rotation(FreeCAD.Vector(_xrot, _yrot, _zrot), _rot),
            FreeCAD.Vector(0, 0, 0),
        )

        # List Geometry to edit list of points

    # Properties added after the first release, with their defaults. Documents
    # saved by older versions do not have them.
    _OPTIONAL_PROPERTIES = (
        ("App::PropertyInteger", "NacaNbrPoint", "NacaProfil", 0),
        (APP_PROPERTY_BOOL, "finite_TE", "NacaProfil", False),
        (APP_PROPERTY_BOOL, "useSpline", "Rib", True),
        (APP_PROPERTY_BOOL, "splitSpline", "Rib", False),
        ("App::PropertyLength", "Thickness", "Rib", 0),
        ("App::PropertyLength", "wingkey", "Rib", 0),
        ("App::PropertyVectorList", "Coordinates", "Rib", []),
    )

    def onDocumentRestored(self, fp):
        """Re-attach the proxy and add properties missing from old documents."""
        fp.Proxy = self
        ensure_properties(fp, BLEND_PROPERTIES)
        if "Cutouts" not in fp.PropertiesList:
            fp.addProperty("App::PropertyLinkList", "Cutouts", "Rib", "Structure elements that cut this rib")
        if "ThicknessSide" not in fp.PropertiesList:
            fp.addProperty("App::PropertyEnumeration", "ThicknessSide", "Rib", "Side of the rib plane the thickness is extruded to")
            fp.ThicknessSide = ["+Y", "centered", "-Y"]
            fp.ThicknessSide = "+Y"
        for ptype, name, group, default in self._OPTIONAL_PROPERTIES:
            if name not in fp.PropertiesList:
                fp.addProperty(ptype, name, group, "")
                setattr(fp, name, default)
        # profile saved with an absolute path from another install
        fixed = resolve_profile_path(fp.RibProfil)
        if fixed != fp.RibProfil:
            FreeCAD.Console.PrintWarning(
                "%s: profile %s not found, using %s\n"
                % (fp.Name, fp.RibProfil, fixed)
            )
            fp.RibProfil = fixed

    def onChanged(self, fp, prop):
        """Do something when a property has changed"""
        if fp.Document is None or fp.Document.Restoring or fp.Document.Transacting:  # loading, or Undo / Redo replaying
            return
        if (str(prop) == "RibProfil") and (
            fp.PropertiesList.__contains__("Coordinates")
        ):
            fp.Coordinates = []

    @staticmethod
    def _cut(fp, shape, solid=False):
        """Apply planar sections before extrusion and axial cutters after it."""
        elements = list(getattr(fp, "Cutouts", None) or [])
        # the lightening holes come last: they are placed on what the spars and the combs left, with a margin to it (roadmap 8.4b.2)
        later = [e for e in elements if hasattr(getattr(e, "Proxy", None), "ribSectionIn")]
        obstacles = []
        if later and not solid:
            # what else goes through the rib, as faces in its plane: a rib with a thickness is cut by the wing key as a solid, so the key is not in its profile
            for other in elements:
                if other in later:
                    continue
                section = getattr(getattr(other, "Proxy", None), "ribSection", None)
                try:
                    obstacles += list(section(other, fp)) if section is not None else []
                except Exception:  # noqa: BLE001 - a broken element must not break the rib (it is reported when it is applied)  # nosec B110
                    pass
        for element in [e for e in elements if e not in later] + later:
            proxy = getattr(element, "Proxy", None)
            cutter = getattr(proxy, "ribCutters", None)
            if element in later:
                if solid:
                    continue  # a hole is drawn in the plane of the rib, before the extrusion
                operation = lambda el, rib, current=shape: proxy.ribSectionIn(el, rib, current, obstacles)  # noqa: E731
            elif solid:
                operation = cutter
            elif fp.Thickness != 0 and cutter is not None:
                continue
            else:
                operation = getattr(proxy, "ribSection", None)
            if operation is None:
                continue
            try:
                sections = operation(element, fp)
            except Exception as exc:  # a broken element must not break the rib
                FreeCAD.Console.PrintWarning("%s: cut-out of %s ignored (%s)\n" % (fp.Label, element.Label, exc))
                continue
            before = shape
            for section in sections or []:
                shape = shape.cut(section)
            size = (lambda sh: sh.Volume) if solid else (lambda sh: sh.Area)
            if size(before) > 0 and size(shape) <= 1e-6 * size(before):
                # the element is larger than the rib (a spar on the 2 mm tip of an
                # elliptic wing): cutting it would leave nothing to loft through
                FreeCAD.Console.PrintWarning("%s: %s is larger than the rib, cut-out ignored\n" % (fp.Label, element.Label))
                shape = before
        return shape

    def execute(self, fp):
        #   Do something when doing a recomputation, this method is mandatory
        # print("--------  Rib execute  --------")

        blended = blendedCoordinates(fp)
        if blended is None and fp.Blended:
            fp.Coordinates = []  # the rib has its own profile again: read it again
        if fp.Blended != (blended is not None):
            fp.Blended = blended is not None
        face, fp.Coordinates = profileFace(fp, blended)
        # FreeCAD.Console.PrintMessage("After Rib generation\n")
        fp.Placement = FreeCAD.Placement(
            FreeCAD.Vector(
                fp.Placement.Base.x, fp.Placement.Base.y, fp.Placement.Base.z
            ),
            FreeCAD.Rotation(
                FreeCAD.Vector(
                    fp.Placement.Rotation.Axis.x,
                    fp.Placement.Rotation.Axis.y,
                    fp.Placement.Rotation.Axis.z,
                ),
                math.degrees(fp.Placement.Rotation.Angle),
            ),
        )  # , FreeCAD.Vector(0,0,0))
        face = self._cut(fp, face)
        if fp.Thickness != 0:
            slab = face.extrude(FreeCAD.Vector(0, fp.Thickness, 0))
            shift = thicknessOffset(fp)
            if shift:
                # move the geometry itself: translate() / transformShape() would change the
                # placement of the shape, which a Part feature copies into its own Placement
                move = FreeCAD.Matrix()
                move.move(FreeCAD.Vector(0, shift, 0))
                slab = slab.transformGeometry(move)
            fp.Shape = self._cut(fp, slab, solid=True)
        else:
            # fp.Shape = Part.Face(Part.Wire(fp.Coordinates))
            fp.Shape = face
        # fp.Placement=FreeCAD.Placement(FreeCAD.Vector(0,0,0),FreeCAD.Rotation(FreeCAD.Vector(fp.Placement.Rotation.Axis.x,fp.Placement.Rotation.Axis.y,fp.Placement.Rotation.Axis.z),fp.Placement.Rotation.Angle))
