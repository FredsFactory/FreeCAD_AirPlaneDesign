"""Global placement of a document object, safe with links."""

import FreeCAD


def global_placement(obj):
    """Placement of ``obj`` in the frame of the document, through the containers that hold it."""
    parents = obj.Parents
    if not parents:
        return obj.Placement
    root, subname = parents[0]
    return FreeCAD.GeoFeature.getGlobalPlacementOf(obj, root, subname)
