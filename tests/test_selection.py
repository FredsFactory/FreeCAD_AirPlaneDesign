"""The selection rule of the editing commands (roadmap 8.1.1), on plain fakes: no FreeCAD, no interface.

Each test states one sentence of the rule written in ``airplanedesign/selection.py``."""
import pathlib
import re

from airplanedesign import selection as SEL


class Proxy:
    pass


class WingRib(Proxy):
    pass


class WingSpar(Proxy):
    pass


class Obj:
    def __init__(self, label, props=(), proxy=None, **values):
        self.Label = label
        self.PropertiesList = list(props)
        self.Proxy = proxy
        self.InList = []
        self.__dict__.update(values)


def build():
    """A wing with two panels; the first holds the root rib and one more rib, the second one the shared rib and a tip rib."""
    root, mid, tip = Obj("Root", proxy=WingRib()), Obj("Mid", proxy=WingRib()), Obj("Tip", proxy=WingRib())
    p1 = Obj("P1", ["Hullcurves", "Ribs"], Ribs=[root, mid])
    p2 = Obj("P2", ["Hullcurves", "Ribs"], Ribs=[mid, tip])
    wing = Obj("Wing", ["WingPanels"], WingPanels=[p1, p2])
    root.InList = [p1, wing]  # the wing holds its root rib too
    mid.InList = [p1, p2]
    tip.InList = [p2]
    p1.InList = [wing]
    p2.InList = [wing]
    spar = Obj("Spar", proxy=WingSpar())
    spar.InList = [wing]
    return wing, p1, p2, root, mid, tip, spar


def test_a_wing_edits_itself():
    wing = build()[0]
    assert SEL.wingFor([wing]) == (wing, None)


def test_a_panel_a_rib_and_a_structure_element_give_the_wing_that_holds_them():
    wing, p1, p2, root, mid, tip, spar = build()
    for obj in (p1, p2, root, mid, tip, spar):
        assert SEL.wingFor([obj]) == (wing, None), obj.Label


def test_the_first_selected_object_that_belongs_to_a_wing_decides():
    wing, p1, *_ = build()
    stranger = Obj("Sketch")
    other = Obj("Other", ["WingPanels"], WingPanels=[])
    assert SEL.wingFor([stranger, p1, other]) == (wing, None)
    assert SEL.wingFor([other, p1]) == (other, None)


def test_something_selected_that_belongs_to_no_wing_is_refused_even_if_the_document_has_one_wing():
    wing = build()[0]
    assert SEL.wingFor([Obj("Sketch")], [wing]) == (None, SEL.NOT_A_WING_PART)


def test_nothing_selected_takes_the_only_wing_of_the_document():
    wing, p1, *_ = build()
    assert SEL.wingFor([], [p1, wing, Obj("Sketch")]) == (wing, None)


def test_nothing_selected_with_no_wing_or_several_wings_is_not_active():
    wing = build()[0]
    other = Obj("Other", ["WingPanels"], WingPanels=[])
    assert SEL.wingFor([], []) == (None, SEL.NO_SELECTION)
    assert SEL.wingFor([], [wing, other]) == (None, SEL.NO_SELECTION)


def test_a_panel_that_no_wing_lists_has_no_wing():
    """While a panel is being created no wing lists it yet: nothing to edit, and no crash."""
    orphan = Obj("P", ["Hullcurves", "Ribs"], Ribs=[])
    assert SEL.wingFor([orphan]) == (None, SEL.NOT_A_WING_PART)


def test_the_rib_command_takes_the_first_selected_rib_and_only_a_rib():
    wing, p1, p2, root, mid, tip, spar = build()
    assert SEL.ribFor([wing, mid, tip]) == (mid, None)
    for refused in ([], [wing], [p1], [spar]):
        assert SEL.ribFor(refused) == (None, SEL.NOT_A_RIB)


def test_every_reason_has_a_message_the_commands_can_show():
    """The editing commands show the text of the reason they get: a reason without a text would raise at the click."""
    source = (pathlib.Path(__file__).resolve().parent.parent / "freecad" / "AirPlaneDesign" / "modules" / "airPlaneWing" / "editCommands.py").read_text(encoding="utf-8")
    for name in ("NO_SELECTION", "NOT_A_WING_PART", "NOT_A_RIB"):
        assert re.search(r"SEL\.%s:" % name, source), name
