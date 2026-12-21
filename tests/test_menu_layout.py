"""The layout of the "Air Plane Design" menu: the nacelle lives in an "Others" sub-menu."""
import pathlib

from airplanedesign import live

COMMANDS = [c for _m, c in live.COMMAND_MODULES]
MENU_ONLY = [c for _m, c in live.MENU_MODULES]
INITGUI = (pathlib.Path(__file__).resolve().parent.parent / "InitGui.py").read_text(encoding="utf-8")


def test_the_nacelle_is_in_the_others_submenu_and_not_in_the_main_menu():
    main, submenus = live.menu_layout(COMMANDS, MENU_ONLY)
    assert "airPlaneDesignNacelle" not in main
    assert submenus == [("Others", ["airPlaneDesignNacelle"])]


def test_no_command_is_lost_or_duplicated():
    main, submenus = live.menu_layout(COMMANDS, MENU_ONLY)
    shown = main + [c for _name, commands in submenus for c in commands]
    assert sorted(shown) == sorted(COMMANDS + MENU_ONLY)


def test_the_other_commands_keep_their_order_in_the_main_menu():
    main, _ = live.menu_layout(COMMANDS, MENU_ONLY)
    expected = [c for c in COMMANDS + MENU_ONLY if c != "airPlaneDesignNacelle"]
    assert main == expected


def test_a_submenu_whose_commands_failed_to_load_is_dropped():
    without_nacelle = [c for c in COMMANDS if c != "airPlaneDesignNacelle"]
    main, submenus = live.menu_layout(without_nacelle, MENU_ONLY)
    assert submenus == []
    assert main == without_nacelle + MENU_ONLY


def test_the_nacelle_stays_in_the_toolbar():
    """Only the menu is regrouped: the toolbar is built from COMMAND_MODULES."""
    assert "airPlaneDesignNacelle" in COMMANDS


def test_init_gui_builds_the_menu_from_the_layout():
    assert "menu_layout(" in INITGUI
    assert "submenus" in INITGUI
