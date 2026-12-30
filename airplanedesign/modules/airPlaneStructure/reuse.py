"""Shapes taken again from a previous recompute when nothing they are computed from has changed.

FreeCAD recomputes every object that depends on a touched one, whether or not what it reads is different; the booleans of the moving
surfaces, the combs and the fuselage are then done again for the same result. A shape is kept by the whole of what it is computed from
(every property of the objects read, see ``state``), not on the object it went to: undo and redo cannot leave an old shape behind.
"""

__title__ = "FreeCAD airPlaneStructure - reuse of unchanged shapes"

from collections import OrderedDict

import FreeCAD

LIMIT = 200  # results kept
_SKIPPED = ("Shape", "Proxy", "ExpressionEngine", "Label", "Label2", "Visibility", "ShapeMaterial")
_results = OrderedDict()


def _plain(value):
    """``value`` of a property as something that compares exactly (no rounded text)."""
    if isinstance(value, (str, int, float, bool, type(None))):
        return value
    if isinstance(value, (list, tuple)):
        return tuple(_plain(v) for v in value)
    if isinstance(value, dict):
        return tuple(sorted((k, _plain(v)) for k, v in value.items()))
    if isinstance(value, FreeCAD.Vector):
        return value.x, value.y, value.z
    if isinstance(value, FreeCAD.Placement):
        return _plain(value.Base), value.Rotation.Q
    if hasattr(value, "Document") and hasattr(value, "Name"):
        return value.Name  # a link: what is read through it is given as an object of its own
    if hasattr(value, "Unit") and hasattr(value, "Value"):
        return value.Value
    return repr(value)


def state(obj, without=()):
    """Every property of ``obj`` (but its shape and how it is shown), as a key."""
    if obj is None:
        return None
    return (obj.Name,) + tuple((name, _plain(getattr(obj, name))) for name in obj.PropertiesList if name not in _SKIPPED and name not in without)


def reuse(key, make):
    """``make()``, or what it gave the last time for the same ``key``. A failure is not kept."""
    if key in _results:
        _results.move_to_end(key)
        return _results[key]
    result = make()
    _results[key] = result
    while len(_results) > LIMIT:
        _results.popitem(last=False)
    return result
