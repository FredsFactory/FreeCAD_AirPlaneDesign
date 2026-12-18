"""Filesystem locations of the workbench, computed from this file.

Using ``FreeCAD.getUserAppDataDir() + "Mod/AirPlaneDesign/..."`` breaks as soon
as the workbench folder is renamed (e.g. a git clone called
``FreeCAD_AirPlaneDesign``) or installed elsewhere. Paths derived from
``__file__`` always point at the files that ship with the code.

This module must stay free of any FreeCAD import so it can be used (and
tested) outside FreeCAD.
"""

import os

# <workbench>/App/paths.py -> <workbench>
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESOURCES_DIR = os.path.join(ROOT_DIR, "resources")
ICONS_DIR = os.path.join(RESOURCES_DIR, "icons")
PROFILE_DIR = os.path.join(ROOT_DIR, "wingribprofil")


def ui_path(name):
    """Return the absolute path of a Qt Designer file in ``resources/``."""
    return os.path.join(RESOURCES_DIR, name)
