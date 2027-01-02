"""Deprecated alias of ``freecad.AirPlaneDesign``, for documents that store ``App.*`` module paths.

Do not add code here and do not import ``App`` from new code (see docs/PHASE7_PLAN.md).
"""
from freecad.AirPlaneDesign import _alias

_warned = False


def _warn_once():
    global _warned
    if _warned:
        return
    _warned = True
    msg = ("AirPlaneDesign: a document uses the deprecated module path 'App.*'; "
           "re-save it to use the current one.\n")
    try:
        import FreeCAD

        FreeCAD.Console.PrintWarning(msg)
    except ImportError:
        import warnings

        warnings.warn(msg.strip(), DeprecationWarning, stacklevel=3)


__path__ = _alias.install(__name__, _warn_once)
