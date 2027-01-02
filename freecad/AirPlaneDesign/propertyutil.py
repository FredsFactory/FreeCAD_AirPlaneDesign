"""Declare the properties of a FreeCAD Python object once, so that a document saved by an older
release (which lacks the properties added since) gets them back when it is loaded.

A proxy keeps its properties in a module-level list of specs, calls :func:`ensure_properties`
in ``__init__`` (new object) and in ``onDocumentRestored`` (loaded document). No FreeCAD import:
it only needs an object with ``PropertiesList`` and ``addProperty``.
"""


def ensure_properties(obj, specs):
    """Add to ``obj`` the properties of ``specs`` it does not have; return the names added.

    ``specs``: ``(type, name, group, doc)`` or ``(type, name, group, doc, default)``. A property
    that exists is left alone (its value is the user's); one that is added takes ``default`` when
    the spec gives one, else the default value of its type."""
    added = []
    for spec in specs:
        ptype, name, group, doc = spec[:4]
        if name in obj.PropertiesList:
            continue
        obj.addProperty(ptype, name, group, doc)
        if len(spec) > 4:
            setattr(obj, name, spec[4])
        added.append(name)
    return added
