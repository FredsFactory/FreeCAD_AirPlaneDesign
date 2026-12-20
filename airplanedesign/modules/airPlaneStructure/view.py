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
