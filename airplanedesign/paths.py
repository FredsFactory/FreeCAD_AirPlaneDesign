"""Filesystem locations of the workbench, computed from this file.

Using ``FreeCAD.getUserAppDataDir() + "Mod/AirPlaneDesign/..."`` breaks as soon
as the workbench folder is renamed (e.g. a git clone called
``FreeCAD_AirPlaneDesign``) or installed elsewhere. Paths derived from
``__file__`` always point at the files that ship with the code.

This module must stay free of any FreeCAD import so it can be used (and
tested) outside FreeCAD.
"""

import os

# <workbench>/airplanedesign/paths.py -> <workbench>
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESOURCES_DIR = os.path.join(ROOT_DIR, "resources")
ICONS_DIR = os.path.join(RESOURCES_DIR, "icons")
PROFILE_DIR = os.path.join(ROOT_DIR, "wingribprofil")


def ui_path(name):
    """Return the absolute path of a Qt Designer file in ``resources/``."""
    return os.path.join(RESOURCES_DIR, name)


def resolve_profile_path(path):
    """Return a usable airfoil ``.dat`` path for ``path``.

    Documents saved on another machine or in another install folder store an
    absolute path that no longer exists. If ``path`` is missing, look for a
    file with the same name under ``PROFILE_DIR`` and return it; otherwise
    return ``path`` unchanged.
    """
    if not path or os.path.isfile(path):
        return path
    name = os.path.basename(path)
    for folder, _dirs, files in os.walk(PROFILE_DIR):
        if name in files:
            return os.path.join(folder, name)
    return path
