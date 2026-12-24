"""The layout of the toolbars and of the "Air Plane Design" menu (roadmap 8.1.1): toolbars Wing / Nacelle / Cavity, menu groups
separated by a line, then a sub-menu per domain."""
import pathlib

from airplanedesign import live

COMMANDS = [c for _m, c in live.COMMAND_MODULES]
MENU_ONLY = [c for _m, c in live.MENU_MODULES]
INITGUI = (pathlib.Path(__file__).resolve().parent.parent / "InitGui.py").read_text(encoding="utf-8")


ALL = COMMANDS + MENU_ONLY


def flat(main, submenus):
    return [c for c in main if c != live.SEPARATOR] + [c for _name, commands in submenus for c in commands]


def test_the_nacelle_and_the_cavity_have_a_submenu_each_and_leave_the_main_menu():
    main, submenus = live.menu_layout(COMMANDS, MENU_ONLY)
    assert "airPlaneDesignNacelle" not in main and "airPlaneDesignCavity" not in main
    assert submenus == [("Nacelle", ["airPlaneDesignNacelle"]), ("Cavity", ["airPlaneDesignCavity"]), ("Plans", ["airPlaneDesignPlanImage", "airPlaneDesignPlanScale"])]


def test_no_command_is_lost_or_duplicated():
    main, submenus = live.menu_layout(COMMANDS, MENU_ONLY)
    assert sorted(flat(main, submenus)) == sorted(ALL)


def test_the_main_menu_has_its_groups_separated_by_one_line_and_never_starts_or_ends_with_one():
    main, _ = live.menu_layout(COMMANDS, MENU_ONLY)
    assert main[0] == "airPlaneDesignPlane" and main[-1] != live.SEPARATOR
    assert main.count(live.SEPARATOR) == len(live.MENU_GROUPS) - 1
    assert all(not (a == b == live.SEPARATOR) for a, b in zip(main, main[1:]))


def test_the_edit_commands_follow_the_creation_commands():
    main, _ = live.menu_layout(COMMANDS, MENU_ONLY)
    assert main.index("airPlaneDesignWingWizard") < main.index("airPlaneDesignEditWing") < main.index("airPlaneDesignEditRib") < main.index("airPlaneDesignStructure")


def test_a_command_that_is_in_no_group_is_added_at_the_end_not_lost():
    main, submenus = live.menu_layout(COMMANDS + ["airPlaneDesignFuture"], MENU_ONLY)
    assert main[-1] == "airPlaneDesignFuture" and main[-2] == live.SEPARATOR
    assert "airPlaneDesignFuture" in flat(main, submenus)


def test_a_group_or_submenu_whose_commands_failed_to_load_is_dropped():
    without = [c for c in COMMANDS if c not in ("airPlaneDesignNacelle", "airPlaneDesignPlane")]
    main, submenus = live.menu_layout(without, MENU_ONLY)
    assert [name for name, _c in submenus] == ["Cavity", "Plans"]
    assert main[0] != live.SEPARATOR and "airPlaneDesignPlane" not in main


def test_the_toolbars_are_wing_nacelle_cavity_and_hold_every_icon_once():
    bars = live.toolbar_layout(COMMANDS)
    assert [name for name, _c in bars] == ["Wing", "Nacelle", "Cavity"]
    assert sorted(c for _n, commands in bars for c in commands) == sorted(COMMANDS)
    assert dict(bars)["Nacelle"] == ["airPlaneDesignNacelle"] and dict(bars)["Cavity"] == ["airPlaneDesignCavity"]


def test_the_editors_have_an_icon_in_the_wing_toolbar():
    wing = dict(live.toolbar_layout(COMMANDS))["Wing"]
    for editor in ("airPlaneDesignEditWing", "airPlaneDesignEditRib", "airPlaneDesignStructure"):
        assert editor in wing


def test_a_toolbar_with_no_loaded_command_is_dropped():
    bars = live.toolbar_layout([c for c in COMMANDS if c != "airPlaneDesignCavity"])
    assert [name for name, _c in bars] == ["Wing", "Nacelle"]


def test_every_toolbar_command_is_a_command_module():
    assert {c for _n, commands in live.TOOLBARS for c in commands} == set(COMMANDS)


def test_init_gui_builds_the_toolbars_and_the_menu_from_the_layouts():
    assert "menu_layout(" in INITGUI and "toolbar_layout(" in INITGUI
    assert "submenus" in INITGUI


def test_the_menu_and_toolbar_titles_are_translated_in_the_workbench_context():
    """FreeCAD looks the title of a menu or a toolbar up in the "Workbench" context (like "&Sketch"); with the
    workbench's own context the French menu kept the English title."""
    import xml.etree.ElementTree as ET

    root = ET.parse(pathlib.Path(__file__).resolve().parent.parent / "translations" / "AirPlaneDesign_fr.ts").getroot()
    contexts = {c.findtext("name"): c for c in root.iter("context")}
    messages = {m.findtext("source"): m.findtext("translation") for m in contexts["Workbench"].iter("message")}
    for title in [t for t, _c in live.MENU_SUBMENUS] + [t for t, _c in live.TOOLBARS]:
        assert messages.get(title), "no French title for %r in the Workbench context" % title
    assert (messages["Wing"], messages["Nacelle"], messages["Cavity"]) == ("Aile", "Nacelle", "Cavité")
