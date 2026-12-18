"""Deprecated alias of the ``airplanedesign`` package.

Documents saved before the package was renamed store module paths such as
``App.modules.airPlaneRib.airPlaneRib`` for their Proxy classes. This package
makes every ``App.<x>`` import resolve to the *same module object* as
``airplanedesign.<x>`` (pickle needs a single class identity), so those
documents keep loading. New documents are saved with the new path.

Do not add code here and do not import ``App`` from new code. It will be
removed in a later release (see docs/PHASE7_PLAN.md).
"""
import importlib
import importlib.abc
import importlib.util
import sys

_PREFIX = __name__ + "."  # "App."
_TARGET = "airplanedesign."
_warned = False


def _warn_once():
    global _warned
    if _warned:
        return
    _warned = True
    msg = (
        "AirPlaneDesign: a document uses the deprecated module path 'App.*'; "
        "re-save it to use 'airplanedesign.*'.\n"
    )
    try:
        import FreeCAD

        FreeCAD.Console.PrintWarning(msg)
    except ImportError:
        import warnings

        warnings.warn(msg.strip(), DeprecationWarning, stacklevel=3)


class _AliasLoader(importlib.abc.Loader):
    def __init__(self, target_name):
        self._target_name = target_name
        self._real_spec = None

    def create_module(self, spec):
        module = importlib.import_module(self._target_name)
        self._real_spec = module.__spec__
        return module  # the real module object, served under both names

    def exec_module(self, module):
        # module_from_spec overwrote __spec__ with the alias spec: restore it
        module.__spec__ = self._real_spec


class _AliasFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if not fullname.startswith(_PREFIX):
            return None
        _warn_once()
        target_name = _TARGET + fullname[len(_PREFIX):]
        real = importlib.util.find_spec(target_name)
        if real is None:
            return None
        spec = importlib.util.spec_from_loader(
            fullname,
            _AliasLoader(target_name),
            is_package=real.submodule_search_locations is not None,
        )
        return spec


if not any(isinstance(f, _AliasFinder) for f in sys.meta_path):
    sys.meta_path.insert(0, _AliasFinder())

# ``import App`` itself: expose the real package's namespace
_real = importlib.import_module("airplanedesign")
__path__ = list(_real.__path__)
