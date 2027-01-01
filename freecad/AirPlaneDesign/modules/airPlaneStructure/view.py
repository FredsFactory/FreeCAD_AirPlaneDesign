"""View provider of the structure elements (spars, wing key, combs, cut-outs).

A ``Part::FeaturePython`` without a Python view proxy has an empty ``DisplayMode``
list in FreeCAD 1.x and draws nothing: the elements were invisible in the 3D view.
The proxy only names the default display mode; there is nothing else to draw."""

__title__ = "FreeCAD airPlaneStructure - view provider"


class ViewProviderStructure:
    def __init__(self, vobj):
        vobj.Proxy = self

    def getDefaultDisplayMode(self):
        return "Flat Lines"

    def attach(self, vobj):
        self.Object = vobj.Object

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def attachView(obj):
    """Give ``obj`` its view provider (a no-op without the interface)."""
    if getattr(obj, "ViewObject", None) is not None:
        ViewProviderStructure(obj.ViewObject)


class ViewProviderKey(ViewProviderStructure):
    """The wing key: the rod and its sleeve are two solids of one shape, drawn in two colours (``colors.KEY`` and ``colors.SLEEVE``), face by face."""

    @staticmethod
    def faceColours(shape):
        """The colour of each face of the key ``shape`` (a compound: the rod first, then the sleeve): ``[(r, g, b), ...]``."""
        from freecad.AirPlaneDesign import colors

        colours = []
        for index, part in enumerate(shape.SubShapes):
            colours += [colors.KEY if index == 0 else colors.SLEEVE] * len(part.Faces)
        return colours

    def updateData(self, obj, prop):
        if prop != "Shape" or obj.Shape.isNull() or obj.ViewObject is None:
            return
        try:
            colours = self.faceColours(obj.Shape)
            if colours and len(colours) == len(obj.Shape.Faces):
                obj.ViewObject.DiffuseColor = colours
        except Exception:  # noqa: BLE001 - a colour is never worth an error  # nosec B110
            pass


def attachKeyView(obj):
    """Give the wing key its view provider (a no-op without the interface)."""
    if getattr(obj, "ViewObject", None) is not None:
        ViewProviderKey(obj.ViewObject)
