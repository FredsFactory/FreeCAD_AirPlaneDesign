"""Reload the workbench code without restarting FreeCAD.

FreeCAD registers a command once: registering the same name again does *not*
replace it, so after editing the code the buttons kept running the old class
until FreeCAD was restarted. Commands are therefore registered through a thin
proxy that looks the real command up in a registry at each use; reloading the
code only has to refresh that registry.

Use from FreeCAD's Python console::

    import freecad.AirPlaneDesign.live as live; live.reload()

or the "Reload AirPlaneDesign code" menu entry. Objects already in an open
document keep the classes they were created with: re-open the document to get
the new object code.
"""

from freecad.AirPlaneDesign.paths import ROOT_DIR
import importlib
import os
import runpy
import sys

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP

# (module, command) of the commands that have an icon; ``TOOLBARS`` below says in which toolbar each one is
COMMAND_MODULES = [
    ("freecad.AirPlaneDesign.modules.airPlanePlane.airPlanePlane", "airPlaneDesignPlane"),
    ("freecad.AirPlaneDesign.modules.airPlaneWing.airPlaneWing", "airPlaneDesignWing"),
    ("freecad.AirPlaneDesign.modules.airPlaneWing.airPlaneWPanel", "airPlaneDesignWingPanel"),
    ("freecad.AirPlaneDesign.modules.airPlaneRib.airPlaneRib", "airPlaneDesignWRib"),
    (
        "freecad.AirPlaneDesign.modules.airPlaneWing.airPlaneWingWizard",
        "airPlaneDesignWingWizard",
    ),
    ("freecad.AirPlaneDesign.modules.airPlaneWing.wingDock", "airPlaneDesignWingDock"),
    ("freecad.AirPlaneDesign.modules.airPlaneWing.editCommands", "airPlaneDesignEditWing"),
    ("freecad.AirPlaneDesign.modules.airPlaneWing.editCommands", "airPlaneDesignEditRib"),
    (
        "freecad.AirPlaneDesign.modules.airPlaneStructure.structureEditor",
        "airPlaneDesignStructure",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneNacelle.airPlaneNacelle",
        "airPlaneDesignNacelle",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneCavity.airPlaneCavityGui",
        "airPlaneDesignCavity",
    ),
]

# The toolbars (roadmap 8.1.1): one per domain, so the nacelle and the cavity no longer sit among the wing icons. FreeCAD
# translates the name of a toolbar or of a menu in the "Workbench" context, not in ours. The plane belongs to the first
# one: every surface hangs from it.
TOOLBARS = [
    (
        QT_TRANSLATE_NOOP("Workbench", "Wing"),
        [
            "airPlaneDesignPlane",
            "airPlaneDesignWing",
            "airPlaneDesignWingPanel",
            "airPlaneDesignWRib",
            "airPlaneDesignWingWizard",
            "airPlaneDesignWingDock",
            "airPlaneDesignEditWing",
            "airPlaneDesignEditRib",
            "airPlaneDesignStructure",
        ],
    ),
    (QT_TRANSLATE_NOOP("Workbench", "Nacelle"), ["airPlaneDesignNacelle"]),
    (QT_TRANSLATE_NOOP("Workbench", "Cavity"), ["airPlaneDesignCavity"]),
]

# The "Air Plane Design" menu, in the order of the work: show / hide the Wing panel, create a plane, the Plans sub-menu, what concerns the
# wing, then the panels, then the ribs. A group is a list of commands, or ``(sub-menu name, commands)`` for a sub-menu in its place; groups are
# separated by a line. Every loaded command appears exactly once: one that is in no group is added at the end; the Nacelle and Cavity sub-menus
# come last.
MENU_GROUPS = [
    ["airPlaneDesignWingDock"],
    ["airPlaneDesignPlane", "airPlaneDesignAircraftWizard", "airPlaneDesignAircraftEdit", "airPlaneDesignFuselage", "airPlaneDesignQuantities", "airPlaneDesignModelScale"],
    (QT_TRANSLATE_NOOP("Workbench", "Plans"), ["airPlaneDesignPlanSheet", "airPlaneDesignPlanSheetEdit", "airPlaneDesignPlanImage", "airPlaneDesignPlanTurn", "airPlaneDesignPlanScale"]),
    [
        "airPlaneDesignWing",
        "airPlaneDesignWingWizard",
        "airPlaneDesignEditWing",
        "airPlaneDesignStructure",
        "airPlaneDesignConvertWing",
        "airPlaneDesignPlanform",
        "airPlaneDesignEllipticWing",
        "airPlaneDesignWingFrame",
        "airPlaneDesignRebuildSketches",
    ],
    ["airPlaneDesignWingPanel", "airPlaneDesignSplitPanel"],
    ["airPlaneDesignWRib", "airPlaneDesignEditRib", "airPlaneDesignRibsPerSection"],
]
MENU_SUBMENUS = [
    (QT_TRANSLATE_NOOP("Workbench", "Nacelle"), ["airPlaneDesignNacelle"]),
    (QT_TRANSLATE_NOOP("Workbench", "Cavity"), ["airPlaneDesignCavity"]),
]
SEPARATOR = "Separator"


def toolbar_layout(loaded):
    """The toolbars as ``[(name, commands), ...]`` with only the commands that loaded; empty toolbars are dropped."""
    present = set(loaded)
    layout = [(name, [c for c in commands if c in present]) for name, commands in TOOLBARS]
    return [(name, commands) for name, commands in layout if commands]


def _commands(group):
    return group[1] if isinstance(group, tuple) else group


def menu_layout(toolbar_commands, menu_only_commands, loaded=None):
    """The menu as ``(main, [(submenu_name, commands), ...])``.

    ``main`` lists ``MENU_GROUPS`` separated by ``SEPARATOR``; a sub-menu that sits among the groups is an item ``(name, commands)`` of ``main``.
    ``toolbar_commands`` and ``menu_only_commands`` are the commands that loaded; a command that is in no group and no sub-menu goes at the end,
    and a sub-menu left empty (its commands failed to load) is dropped. The second value is the sub-menus that come after the main menu.
    ``loaded`` is only a filter for the sub-menu commands (default: the commands given)."""
    available = list(toolbar_commands) + list(menu_only_commands)
    present = set(available if loaded is None else loaded)
    in_submenus = {c for _name, commands in MENU_SUBMENUS for c in commands}
    grouped = {c for group in MENU_GROUPS for c in _commands(group)}
    main, seen = [], set()
    for group in MENU_GROUPS:
        shown = [c for c in _commands(group) if c in available]
        if shown:
            if main:
                main.append(SEPARATOR)
            main += [(group[0], shown)] if isinstance(group, tuple) else shown
            seen.update(shown)
    rest = [c for c in available if c not in grouped and c not in in_submenus and c not in seen]
    if rest:
        main += ([SEPARATOR] if main else []) + rest
    submenus = []
    for name, commands in MENU_SUBMENUS:
        shown = [c for c in commands if c in present]
        if shown:
            submenus.append((name, shown))
    return main, submenus


# commands that are in the menu only (not in the toolbar)
MENU_MODULES = [
    ("freecad.AirPlaneDesign.modules.airPlaneFuselage.fuselageCommand", "airPlaneDesignFuselage"),
    ("freecad.AirPlaneDesign.modules.airPlaneAircraft.quantitiesPanel", "airPlaneDesignQuantities"),
    (
        "freecad.AirPlaneDesign.modules.airPlaneWing.wingConvert",
        "airPlaneDesignConvertWing",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneWing.panelSplit",
        "airPlaneDesignSplitPanel",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneWing.panelRibs",
        "airPlaneDesignRibsPerSection",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneWing.planform",
        "airPlaneDesignPlanform",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneWing.planform",
        "airPlaneDesignEllipticWing",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneWing.wingRepair",
        "airPlaneDesignRebuildSketches",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneWing.wingFrame",
        "airPlaneDesignWingFrame",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlanePlans.planCommand",
        "airPlaneDesignPlanImage",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlanePlans.planCommand",
        "airPlaneDesignPlanScale",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneAircraft.aircraftWizard",
        "airPlaneDesignAircraftWizard",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlaneAircraft.aircraftWizard",
        "airPlaneDesignAircraftEdit",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlanePlans.planCommand",
        "airPlaneDesignPlanTurn",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlanePlans.sheetWizard",
        "airPlaneDesignPlanSheet",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlanePlans.sheetWizard",
        "airPlaneDesignPlanSheetEdit",
    ),
    (
        "freecad.AirPlaneDesign.modules.airPlanePlans.modelScale",
        "airPlaneDesignModelScale",
    ),
]

# modules that survive a reload (this registry must not be lost)
_PACKAGE = "freecad.AirPlaneDesign"
_KEEP = {"airplanedesign", "airplanedesign.live", _PACKAGE, _PACKAGE + ".live", _PACKAGE + "._alias"}
# names under which saved documents / old code import the package
_ALIASES = (
    "App",
    "airPlanePlane",
    "airPlaneRib",
    "airPlaneWing",
    "airPlaneWPanel",
    "airPlanePanel",
)

# The registry lives on ``sys``, not in this module: FreeCAD's proxies keep
# using the namespace of the module copy that registered them, so every copy of
# this module (e.g. one re-imported by a test script that cleared sys.modules)
# must see the same registry or reloaded code would never reach the buttons.
_state = sys.__dict__.setdefault(
    "_airplanedesign_live", {"registry": {}, "proxied": set()}
)
_registry = _state["registry"]  # command name -> command running the latest code
_proxied = _state["proxied"]  # command names already registered with FreeCAD


class _LiveCommand:
    """What FreeCAD sees: forwards every call to the latest registered command."""

    def __init__(self, name):
        self._name = name

    def GetResources(self):
        return _registry[self._name].GetResources()

    def IsActive(self):
        command = _registry[self._name]
        return command.IsActive() if hasattr(command, "IsActive") else True

    def Activated(self, *args):
        return _registry[self._name].Activated(*args)


def register(name, command):
    """Register ``command`` as FreeCAD command ``name``, or refresh its code."""
    _registry[name] = command
    if name not in _proxied:
        import FreeCADGui

        FreeCADGui.addCommand(name, _LiveCommand(name))
        _proxied.add(name)


def purge_modules():
    """Forget every loaded workbench module so the next import reads the files."""
    gone = []
    for name in list(sys.modules):
        root = name.split(".")[0]
        if ((root == "airplanedesign" or name == _PACKAGE or name.startswith(_PACKAGE + ".")) and name not in _KEEP) or root in _ALIASES:
            module = sys.modules.pop(name)
            gone.append(name)
            # the parent package keeps the module as an attribute: ``from freecad.AirPlaneDesign import automation`` would
            # still return the OLD module after the purge (found while checking 8.0.1a in the GUI)
            parent_name, _dot, child = name.rpartition(".")
            parent = sys.modules.get(parent_name)
            if parent is not None and getattr(parent, child, None) is module:
                delattr(parent, child)
    importlib.invalidate_caches()
    return gone


def _close_dock():
    """The wing panel (dock) keeps the classes it was made with and its observers: close it before the modules are purged.
    Returns True when it was open, so that ``reload`` opens it again on the new code."""
    module = sys.modules.get("freecad.AirPlaneDesign.modules.airPlaneWing.wingDock")
    if module is None:
        return False
    try:
        return bool(module.shutdown())
    except Exception:  # noqa: BLE001 - a broken dock must not stop the reload
        return False


def reload():
    """Reload the code of all command modules; returns ``(loaded, failed)``."""
    dock_was_open = _close_dock()
    purged = purge_modules()
    loaded, failed = [], {}
    for module_name, command in COMMAND_MODULES + MENU_MODULES:
        try:
            importlib.import_module(module_name)
            loaded.append(command)
        except Exception as exc:  # keep going: one broken module must not hide the rest
            failed[command] = "%s: %s" % (type(exc).__name__, exc)
    register_reload_command()  # the menu entry itself follows the new code too
    if dock_was_open:
        try:
            importlib.import_module("freecad.AirPlaneDesign.modules.airPlaneWing.wingDock").showDock()
        except Exception as exc:  # noqa: BLE001
            failed["airPlaneDesignWingDock"] = "%s: %s" % (type(exc).__name__, exc)
    try:
        import FreeCAD

        write = FreeCAD.Console.PrintMessage
        error = FreeCAD.Console.PrintError
    except ImportError:
        write = error = print
    write(
        "AirPlaneDesign: code reloaded (%d modules refreshed, %d commands)\n"
        % (len(purged), len(loaded))
    )
    for command, why in failed.items():
        error("AirPlaneDesign: %s not reloaded: %s\n" % (command, why))
    return loaded, failed


class _ReloadCommand:
    def GetResources(self):
        return {
            "MenuText": "Reload AirPlaneDesign code",
            "ToolTip": "Reload the workbench code without restarting FreeCAD "
            "(re-open documents to get the new object code)",
        }

    def IsActive(self):
        return True

    def Activated(self):
        reload()


DEMO_SCRIPT = os.path.join(ROOT_DIR, "scripts", "aircraft_video_demo.py")
_demo = {"running": False}


class _DemoCommand:
    """Play the demonstration of the workbench in this FreeCAD (``scripts/aircraft_video_demo.py``), to be filmed."""

    def GetResources(self):
        return {
            "MenuText": "Play the AirPlaneDesign demonstration",
            "ToolTip": "Make an invented aircraft step by step, with captions, to be filmed with the screen recorder "
            "(a new document; several minutes)",
        }

    def IsActive(self):
        return not _demo["running"] and os.path.isfile(DEMO_SCRIPT)

    def Activated(self):
        if _demo["running"]:  # the window keeps living while the story plays
            return
        _demo["running"] = True
        try:
            runpy.run_path(DEMO_SCRIPT, run_name="apd_demo")
        finally:
            _demo["running"] = False


def register_reload_command():
    register("airPlaneDesignReloadCode", _ReloadCommand())
    register("airPlaneDesignDemo", _DemoCommand())
