"""The fuselage in the tree, with its formers and stringers under it; a double-click shows it in the panel."""

import os

from freecad.AirPlaneDesign.paths import ICONS_DIR

COMPUTED_EDGE = (0.72, 0.72, 0.72)  # light grey: the sections computed between the stations


def colourEdges(vobj):
    """The edges of the computed sections lighter than those of the stations and of the cuts."""
    from . import fuselageObject as FO

    computed = FO.computedEdges(vobj.Object)
    plain = vobj.LineColor
    vobj.LineColorArray = [COMPUTED_EDGE if c else plain for c in computed] if any(computed) else [plain]


class ViewProviderFuselage:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.ViewObject = vobj

    def getIcon(self):
        return os.path.join(ICONS_DIR, "fuselage.svg")

    def updateData(self, obj, prop):
        if prop == "Shape" and not obj.Shape.isNull() and getattr(obj, "ViewObject", None) is not None:
            colourEdges(obj.ViewObject)

    def claimChildren(self):
        from . import fuselageStructure as FS

        body = self.ViewObject.Object
        from . import fuselageObject as FO

        return FO.spinnerObjects(body) + _extras(body) + FS.formersOf(body) + FS.stringersOf(body)

    def onDelete(self, vobj, subelements):
        from . import fuselageStructure as FS

        from . import fuselageObject as FO

        body = vobj.Object
        for name in [o.Name for o in FO.spinnerObjects(body) + _extras(body) + FS.formersOf(body) + FS.stringersOf(body)]:
            body.Document.removeObject(name)  # they are nothing without it
        return True

    def doubleClicked(self, vobj):
        from . import fuselagePanel

        fuselagePanel.show(vobj.Object)
        return True

    def dumps(self):
        return None

    def loads(self, state):
        return None


def _extras(body):
    """The canopy and the hatch of the fuselage."""
    from . import canopy as C
    from . import fuselageStructure as FS

    return [o for o in (C.canopyOf(body), FS.hatchOf(body)) if o is not None]


class ViewProviderPart:
    """A former or a stringer."""

    def __init__(self, vobj):
        vobj.Proxy = self
        vobj.ShapeColor = (0.82, 0.66, 0.43)  # balsa and plywood

    def doubleClicked(self, vobj):
        from . import fuselagePanel

        fuselagePanel.show(vobj.Object.Fuselage).showPart(vobj.Object)
        return True

    def onDelete(self, vobj, subelements):
        from . import fuselageStructure as FS

        for other in FS.formersOf(vobj.Object.Fuselage) + FS.stringersOf(vobj.Object.Fuselage):
            other.touch()  # its notch goes, or the stringers lose an anchor
        return True

    def dumps(self):
        return None

    def loads(self, state):
        return None


class ViewProviderStructure(ViewProviderPart):
    """The single structure object of 8.7.6, in documents made then."""
