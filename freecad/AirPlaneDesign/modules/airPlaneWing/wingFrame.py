"""The local frame of a lifting surface (roadmap 8.0.1b, design of ``docs/SPIKE_8.0.0_LOCAL_FRAME.md``).

A surface can live in its own ``App::Part``: the engine keeps working in the local frame of the wing (span along Y), the
Part carries the placement of the surface in the model (a stabiliser behind the wing, a fin standing up). A wing that is
not in a Part is a wing in the global frame, which is the same thing as a Part at the identity: wrapping never changes
the geometry, and the 3D shapes of an old document are the same before and after.

* ``membersOf(wing)``: every object that belongs to the wing, by the links (never through a ``Plane``, which links all
  its wings, nor through a frame);
* ``linkCavityOutputs(wing)``: the cavity outputs are frozen shapes with no link; they get one (``Panel``) so that the
  closure finds them, from the label ``HollowShell (WingPanel0)`` for the documents that predate it;
* ``canWrap(wing)`` says why a wing cannot be framed (it then stays as it is); ``wrapWing(wing)`` does it, in one undo step;
* ``frameOf(obj)`` and ``adopt(wing, objects)`` are for the commands that create objects in a framed wing (8.0.1c).
"""

__title__ = "FreeCAD Airplane Design - wing frame"

import re

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

from .wingCommon import FreeCAD, FreeCADGui, os, smWB_icons_path  # noqa: F401

CAVITY_LABEL = re.compile(r"^(HollowShell|CavityVoid|OuterSkin) \((.+)\)$")


class FrameError(ValueError):
    """The wing cannot be put in a frame (the message says why and what to do)."""


def _kind(obj):
    return type(getattr(obj, "Proxy", None)).__name__


def isWing(obj):
    return obj is not None and "WingPanels" in getattr(obj, "PropertiesList", [])


def frameOf(obj):
    """The ``App::Part`` that holds ``obj`` (a wing, a rib, any member), or None: the global frame."""
    try:
        parent = obj.getParentGeoFeatureGroup()
    except (AttributeError, ReferenceError):
        return None
    return parent if parent is not None and parent.TypeId == "App::Part" else None


def _isCavityOutput(obj):
    return obj.TypeId == "Part::Feature" and getattr(obj, "Proxy", None) is None and bool(CAVITY_LABEL.match(obj.Label or ""))


def _panelsByLabel(doc):
    out = {}
    for o in doc.Objects:
        if _kind(o) == "WingPanel":
            out.setdefault(o.Label, []).append(o)
    return out


def linkCavityOutputs(wing):
    """Give the cavity outputs of the panels of ``wing`` the ``Panel`` link they lack. Returns ``(linked, ambiguous)``:
    the outputs that got a link, and the outputs whose label names several panels (left alone)."""
    doc = wing.Document
    by_label = _panelsByLabel(doc)
    mine = {p.Name for p in wing.WingPanels}
    linked, ambiguous = [], []
    for o in doc.Objects:
        if not _isCavityOutput(o) or ("Panel" in o.PropertiesList and o.Panel is not None):
            continue
        label = CAVITY_LABEL.match(o.Label).group(2)
        candidates = by_label.get(label, [])
        if len(candidates) != 1:
            if any(c.Name in mine for c in candidates):
                ambiguous.append(o)
            continue
        if candidates[0].Name not in mine:
            continue
        if "Panel" not in o.PropertiesList:
            o.addProperty("App::PropertyLink", "Panel", "Cavity", "The panel this cavity output was cut from")
        o.Panel = candidates[0]
        linked.append(o)
    return linked, ambiguous


def membersOf(wing):
    """``{name: object}`` of everything that belongs to ``wing``: the closure over the links (out and in) from the wing,
    not going through a ``Plane`` or a ``Fuselage`` (they link all the wings), a frame or an origin. Another wing found in the closure means
    the two share objects: it is part of the result, ``canWrap`` refuses it."""
    seen, todo = {}, [wing]
    while todo:
        o = todo.pop()
        if o.Name in seen or o.TypeId.startswith("App::Origin") or o.TypeId in ("App::Line", "App::Plane", "App::Part") or _kind(o) in ("Plane", "Fuselage"):
            continue
        seen[o.Name] = o
        todo += list(o.OutList) + list(o.InList)
    return seen


def canWrap(wing):
    """None when ``wing`` can be put in a frame, else the reason (a sentence that says what to do). Reads only: the
    cavity outputs without a link are linked by ``wrapWing``, inside its transaction."""
    if not isWing(wing):
        return "%s is not a wing" % getattr(wing, "Label", wing)
    if frameOf(wing) is not None:
        return "%s is already in a frame (%s)" % (wing.Label, frameOf(wing).Label)
    for panel in wing.WingPanels:
        if "Ribs" not in panel.PropertiesList:
            return "%s is a panel of an older format (it holds no ribs): rebuild the wing with the wizard first" % panel.Label
    return _closureProblem(wing)


def _closureProblem(wing):
    members = membersOf(wing)
    others = sorted(o.Label for o in members.values() if isWing(o) and o is not wing)
    if others:
        return "%s shares objects with %s: it cannot have a frame of its own" % (wing.Label, ", ".join(others))
    foreign = sorted(o.Label for o in members.values() if o.getParentGeoFeatureGroup() is not None)
    if foreign:
        return "%s has objects that are already in another container (%s)" % (wing.Label, ", ".join(foreign[:4]))
    return None


def wrapWing(wing, placement=None, label=None):
    """Put ``wing`` and everything that belongs to it in a new ``App::Part``, at ``placement`` (default: the identity,
    nothing moves), as ONE undo step. Returns the Part. ``FrameError`` (nothing touched) when the wing cannot be framed."""
    doc = wing.Document
    if not isWing(wing):
        raise FrameError("%s is not a wing" % getattr(wing, "Label", wing))
    if frameOf(wing) is not None:
        raise FrameError("%s is already in a frame (%s)" % (wing.Label, frameOf(wing).Label))
    for panel in wing.WingPanels:
        if "Ribs" not in panel.PropertiesList:
            raise FrameError("%s is a panel of an older format (it holds no ribs): rebuild the wing with the wizard first" % panel.Label)
    from freecad.AirPlaneDesign.undo import undoStep

    with undoStep(doc, "Wing frame"):  # re-entrant: inside the step of a command that builds several surfaces it is part of that step
        linkCavityOutputs(wing)  # inside the transaction: undone with the rest
        reason = _closureProblem(wing)
        if reason:
            raise FrameError(reason)
        members = list(membersOf(wing).values())
        part = doc.addObject("App::Part", "WingFrame")
        part.Label = label or translate("WingFrame", "%s frame") % wing.Label
        part.Group = members
        if placement is not None:
            part.Placement = placement
    return part


def showFrame(wing, plane):
    """In the tree of the aircraft ``plane`` show the frame of ``wing`` instead of the wing it holds (a wing can be in only one container, so it is the frame that is in the
    group of the aircraft). Nothing to do when the wing has no frame or ``plane`` is None. Inside the caller's undo step."""
    frame = frameOf(wing) if (plane is not None and isWing(wing)) else None
    if frame is not None:
        plane.Group = [o for o in plane.Group if o is not wing and o is not frame] + [frame]
    return frame


def syncFrame(wing):
    """Put in the frame of ``wing`` everything that belongs to it and is still outside (the ribs a panel has just rebuilt,
    the sketches, the structure and the cavity a command has just created). Idempotent and cheap when the wing has no
    frame; every command that creates objects calls it at its end (roadmap 8.0.1c). Objects already in another container,
    and a wing that shares objects with another wing, are left alone. Returns the objects that were moved."""
    part = frameOf(wing) if isWing(wing) else None
    if part is None:
        return []
    members = membersOf(wing)
    if any(isWing(o) and o is not wing for o in members.values()):
        return []  # the closure leaked into another wing: moving it would take that wing's objects
    todo = [o for o in members.values() if o.getParentGeoFeatureGroup() is None]
    if todo:
        part.Group = list(part.Group) + todo
    return todo


def wingOfPanel(panel):
    """The wing that lists ``panel`` among its panels (None while it is being created)."""
    return next((w for w in getattr(panel, "InList", []) if isWing(w) and panel in (w.WingPanels or [])), None)


def adopt(wing, objects):
    """Put newly created ``objects`` in the frame of ``wing`` when it has one (nothing to do in the global frame)."""
    part = frameOf(wing)
    if part is None:
        return None
    todo = [o for o in objects if o is not None and o.getParentGeoFeatureGroup() is None]
    if todo:
        part.Group = list(part.Group) + todo
    return part


class CommandWingFrame:
    "Menu command: put the selected wing in its own frame (an App::Part), nothing moves."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "wing2.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignWingFrame", "Put the wing in its own frame"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "airPlaneDesignWingFrame",
                "Put the wing and everything that belongs to it (ribs, panels, structure, cavity) in a container "
                "of its own, so that the surface can be moved and rotated as a whole. Nothing moves when it is done; "
                "Undo takes it back",
            ),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from .wpanelObject import WingPanel

        wing = None
        for s in FreeCADGui.Selection.getSelectionEx():
            wing = s.Object if isWing(s.Object) else WingPanel._wingOf(s.Object)
        if wing is None:
            FreeCAD.Console.PrintError("Put the wing in its own frame: select a wing (or one of its panels)\n")
            return
        try:
            part = wrapWing(wing)
        except FrameError as exc:
            FreeCAD.Console.PrintError("Put the wing in its own frame: %s\n" % exc)
            return
        FreeCAD.Console.PrintMessage("%s is now in %s: move or rotate that container to place the surface\n" % (wing.Label, part.Label))


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignWingFrame", CommandWingFrame())
