"""Serve the modules of this package under their former names.

Documents saved by earlier versions store the module path of their Proxy classes (``App.modules...``, then
``airplanedesign.modules...``), and scripts use ``from airplanedesign import automation``. An alias resolves to the
*same module object* as the real name: pickle and ``isinstance`` need a single class identity.
"""
import importlib
import importlib.abc
import importlib.util
import sys

TARGET = __name__.rsplit(".", 1)[0]  # freecad.AirPlaneDesign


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
    def __init__(self, prefix, on_use):
        self.prefix = prefix
        self._on_use = on_use

    def find_spec(self, fullname, path=None, target=None):
        if not fullname.startswith(self.prefix + "."):
            return None
        if self._on_use is not None:
            self._on_use()
        target_name = TARGET + fullname[len(self.prefix):]
        real = importlib.util.find_spec(target_name)
        if real is None:
            return None
        return importlib.util.spec_from_loader(fullname, _AliasLoader(target_name),
                                               is_package=real.submodule_search_locations is not None)


def install(prefix, on_use=None):
    """Alias ``prefix.<x>`` to ``freecad.AirPlaneDesign.<x>``; returns the ``__path__`` of the alias package."""
    if not any(getattr(finder, "prefix", None) == prefix for finder in sys.meta_path):
        sys.meta_path.insert(0, _AliasFinder(prefix, on_use))
    return list(importlib.import_module(TARGET).__path__)
