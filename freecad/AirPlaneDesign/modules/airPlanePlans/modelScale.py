"""Scale the model 1:n (roadmap 8.3.4): *Air Plane Design > Scale the model...*

The aircraft (or a wing) is scaled about the origin by ``factor`` (1:5 = 0.2) in ONE undo step: the panels (span, chords, sweep, dihedral), the
positions along the span and the chord of the structure (spars, combs, key, cut-outs), the frame placement of the wing and the reference dimensions of
the fuselage. The percentages (chord positions) do not change: they follow the chords.

What is **material** does not scale by default: a 1:5 model is still built from 3 mm balsa. The rib thickness, the section of the spars (width, height,
wall), the rod and its sleeve, the slots and teeth of the combs, the clearances and the offsets from the surfaces keep their value; ``materials=True``
scales them too (an exact reduction, which may make parts that cannot be made). The wall of a cavity is not changed in either case: rebuild the cavity.
Nothing is touched when the scaled model would leave the limits of the edits or when a wing has curved edges (an elliptic wing): ``ScaleError``.
"""

__title__ = "AirPlaneDesign - scale the model"

import re

import FreeCAD

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

from . import planImages as PI

try:
    import FreeCADGui
except ImportError:  # pragma: no cover - no interface
    FreeCADGui = None

# lengths that are the geometry of the model (they scale in both modes), by kind of structure object
GEOMETRY = {
    "WingSpar": ("YStart", "YEnd", "ZOffset"),
    "WingComb": ("YStart", "YEnd", "ChordOffset"),
    "WingKey": ("X", "Z", "YStart", "Length", "SleeveLength"),
    "WingCutout": ("Width", "Height", "CornerRadius"),
    "WingLightening": ("YStart", "YEnd", "CornerRadius"),
}
# lengths that are the material (they scale only with ``materials``)
MATERIAL = {
    "WingSpar": ("Width", "Height", "Wall", "Clearance"),
    "WingComb": ("Width", "LowerOffset", "UpperOffset", "SlotWidth", "SlotOffset", "SlotDepth", "TeethDepth", "Clearance"),
    "WingKey": ("Diameter", "SleeveDiameter", "Clearance"),
    "WingLightening": ("MinMaterial",),
}
EXTRA_GEOMETRY = ("Position", "RootX")  # the orientation of a structure object (from the leading edge of the root rib)
FUSELAGE = ("fuselageLength", "fuselageHeight", "fuselageWidth")


class ScaleError(Exception):
    """The model cannot be scaled (the message says why); nothing was changed."""


def parseRatio(text):
    """The factor of ``"1:5"`` (0.2), ``"5"`` (1:5 too), ``"2:1"`` (2), ``"1/5"``; ``ScaleError`` otherwise."""
    match = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(?:[:/]\s*(\d+(?:[.,]\d+)?))?\s*", text or "")
    if not match:
        raise ScaleError(translate("ModelScale", "'%s' is not a scale: write 1:5 (a model five times smaller), or just 5") % text)
    first = float(match.group(1).replace(",", "."))
    if match.group(2) is None:
        value = 1.0 / first if first else 0.0
    else:
        second = float(match.group(2).replace(",", "."))
        value = first / second if second else 0.0
    if value <= 0:
        raise ScaleError(translate("ModelScale", "the scale must be positive"))
    return value


def _kind(obj):
    proxy = getattr(obj, "Proxy", None)
    return type(proxy).__name__ if proxy is not None else ""


def _wings(target):
    if PI.isPlane(target):
        return list(target.Wings or [])
    return [target]


def _cutouts(wing):
    found = {}
    for panel in wing.WingPanels:
        for rib in list(getattr(panel, "Ribs", []) or []):
            for cut in getattr(rib, "Cutouts", []) or []:
                found[cut.Name] = cut
    return list(found.values())


def _elements(wing):
    return list(getattr(wing, "StructureElements", []) or []) + _cutouts(wing)


def _scaled(obj, names, factor):
    """``[(object, property, new value)]`` for the properties of ``names`` the object has."""
    return [(obj, n, float(getattr(obj, n)) * factor) for n in names if n in obj.PropertiesList]


def _frameOf(wing):
    from freecad.AirPlaneDesign.modules.airPlaneWing import wingFrame

    return wingFrame.frameOf(wing)


def _plan(target, factor, materials):
    """What a scaling changes, validated: ``(panel_values, property_changes)``. Raises before anything is touched."""
    from freecad.AirPlaneDesign.modules.airPlaneWing import panelEdit as PE

    panel_values, changes = [], []
    for wing in _wings(target):
        try:
            for panel in wing.WingPanels:
                geo = PE.geometryOf(wing, panel)
                scaled = {k: v * factor for k, v in geo.items()}
                for field, value in scaled.items():
                    PE.check(field, value)
                panel_values.append((wing, panel, geo, scaled))
                if materials and "RibThickness" in panel.PropertiesList:
                    value = float(panel.RibThickness) * factor
                    PE.check("thickness", value)
                    changes.append((panel, "RibThickness", value))
        except PE.PanelEditError as exc:
            raise ScaleError(translate("ModelScale", "%s cannot be scaled by %g: %s") % (wing.Label, factor, exc))
        for obj in _elements(wing):
            kind = _kind(obj)
            names = tuple(GEOMETRY.get(kind, ())) + tuple(n for n in EXTRA_GEOMETRY if n in obj.PropertiesList)
            changes += _scaled(obj, names, factor)
            if materials:
                changes += _scaled(obj, MATERIAL.get(kind, ()), factor)
            if "SplitAt" in obj.PropertiesList:
                changes.append((obj, "SplitAt", [float(v) * factor for v in obj.SplitAt]))
        frame = _frameOf(wing)
        if frame is not None:
            changes.append((frame, "Placement", (frame.Placement.Base * factor, frame.Placement.Rotation)))
    if PI.isPlane(target):
        changes += _scaled(target, FUSELAGE, factor)
        for body in [o for o in target.Group if _kind(o) == "Fuselage"]:
            for name in ("StationX", "StationWidth", "StationHeight", "StationZ", "StationCorner"):
                changes.append((body, name, [float(v) * factor for v in getattr(body, name)]))
            changes.append((body, "Placement", (body.Placement.Base * factor, body.Placement.Rotation)))
        for frame in [o for o in target.Group if _kind(o) == "FuselageStructure"]:
            changes += _scaled(frame, ("MotorX",) + (("MotorThickness", "StringerSize") if materials else ()), factor)
            changes.append((frame, "FormerX", [float(v) * factor for v in frame.FormerX]))
            if materials:
                changes.append((frame, "FormerThickness", [float(v) * factor for v in frame.FormerThickness]))
    return panel_values, changes


def scaleModel(target, factor, materials=False):
    """Scale the aircraft (or the wing) ``target`` by ``factor`` in one undo step; returns a dict (``wings``, ``panels``, ``changed``: properties
    changed). The ribs and the structure follow through the recompute."""
    from freecad.AirPlaneDesign.modules.airPlaneWing import panelEdit as PE
    from freecad.AirPlaneDesign.undo import undoStep

    if not factor > 0:
        raise ScaleError(translate("ModelScale", "the scale must be positive"))
    panel_values, changes = _plan(target, factor, materials)
    wings = list(dict.fromkeys(w for w, _p, _g, _s in panel_values))
    if abs(factor - 1.0) < 1e-12:
        return {"wings": len(wings), "panels": len(panel_values), "changed": 0}
    with undoStep(target.Document, translate("ModelScale", "Scale the model")):
        for wing in wings:
            mine = [(p, g, s) for w, p, g, s in panel_values if w is wing]
            # the root chord first, then each panel: tip chord, span, sweep, dihedral (a panel moves everything after it, rigidly)
            PE.setGeometry(wing, mine[0][0], "root_chord", mine[0][2]["root_chord"])
            for panel, _geo, scaled in mine:
                for field in ("tip_chord", "span", "sweep", "dihedral"):
                    PE.setGeometry(wing, panel, field, scaled[field])
        for obj, name, value in changes:
            setattr(obj, name, FreeCAD.Placement(*value) if name == "Placement" else value)
    return {"wings": len(wings), "panels": len(panel_values), "changed": len(changes)}


class CommandScaleModel:
    "Scale the selected aircraft (or wing) 1:n."

    def GetResources(self):
        return {
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignModelScale", "Scale the model..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignModelScale", "Scale the selected aircraft (or wing) 1:n, in one undo step: the dimensions and the positions "
                                         "of the structure follow, the material (rib thickness, section of the spars, slots) keeps its value unless you ask to scale it too"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from PySide import QtWidgets

        from freecad.AirPlaneDesign.modules.airPlaneWing import wingFrame

        main = FreeCADGui.getMainWindow()
        title = translate("ModelScale", "Scale the model")
        target = PI.planeOfSelection()
        if target is None:
            target = next((s for s in FreeCADGui.Selection.getSelection() if wingFrame.isWing(s)), None)
        if target is None:
            QtWidgets.QMessageBox.information(main, title, translate("ModelScale", "Select an aircraft (or a wing) in the tree first."))
            return
        text, ok = QtWidgets.QInputDialog.getText(main, title, translate("ModelScale", "Scale of %s (1:5 = five times smaller; 2:1 = twice as big):") % target.Label, text="1:5")
        if not ok:
            return
        box = QtWidgets.QMessageBox(main)
        box.setWindowTitle(title)
        box.setText(translate("ModelScale", "Scale the material too?"))
        box.setInformativeText(translate("ModelScale", "No (recommended): the rib thickness, the section of the spars and the slots keep their value, as the balsa of a small model is still as thick. Yes: everything is scaled."))
        box.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No | QtWidgets.QMessageBox.Cancel)
        box.setDefaultButton(QtWidgets.QMessageBox.No)
        answer = box.exec()
        if answer == QtWidgets.QMessageBox.Cancel:
            return
        try:
            result = scaleModel(target, parseRatio(text), materials=answer == QtWidgets.QMessageBox.Yes)
        except Exception as exc:  # noqa: BLE001 - ScaleError or PanelEditError: say it, nothing was changed
            FreeCAD.Console.PrintError("%s\n" % exc)
            QtWidgets.QMessageBox.warning(main, title, str(exc))
            return
        FreeCAD.ActiveDocument.recompute()
        FreeCAD.Console.PrintMessage(translate("ModelScale", "%s scaled %s: %d wing(s), %d panel(s), %d value(s) changed") % (target.Label, text, result["wings"], result["panels"], result["changed"]) + "\n")
        try:
            FreeCADGui.SendMsgToActiveView("ViewFit")
        except Exception:  # noqa: BLE001 - cosmetic  # nosec B110
            pass


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignModelScale", CommandScaleModel())
