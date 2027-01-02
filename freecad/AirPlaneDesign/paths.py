"""Filesystem locations of the workbench, computed from this file.

Using ``FreeCAD.getUserAppDataDir() + "Mod/AirPlaneDesign/..."`` breaks as soon
as the workbench folder is renamed (e.g. a git clone called
``FreeCAD_AirPlaneDesign``) or installed elsewhere. Paths derived from
``__file__`` always point at the files that ship with the code.

This module must stay free of any FreeCAD import so it can be used (and
tested) outside FreeCAD.
"""

import os

# <workbench>/freecad/AirPlaneDesign/paths.py
PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))  # the code and its data
ROOT_DIR = os.path.dirname(os.path.dirname(PACKAGE_DIR))  # <workbench>: examples, scripts, documentation
RESOURCES_DIR = os.path.join(PACKAGE_DIR, "resources")
ICONS_DIR = os.path.join(RESOURCES_DIR, "icons")
TRANSLATIONS_DIR = os.path.join(PACKAGE_DIR, "translations")
PROFILE_DIR = os.path.join(PACKAGE_DIR, "wingribprofil")


def user_profile_dir():
    """Folder of the airfoils the user saves (``Save as .dat``): outside the workbench folder, which an
    update replaces. FreeCAD's user data folder when FreeCAD is there, ``~/.airplanedesign`` otherwise."""
    try:
        import FreeCAD

        base = FreeCAD.getUserAppDataDir()
    except ImportError:
        base = os.path.join(os.path.expanduser("~"), ".airplanedesign")
    return os.path.join(base, "AirPlaneDesign", "profiles")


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
    for root in (PROFILE_DIR, user_profile_dir()):  # the shipped profiles, then the ones the user saved
        for folder, _dirs, files in os.walk(root):
            if name in files:
                return os.path.join(folder, name)
    return path
