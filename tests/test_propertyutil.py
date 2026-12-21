"""``ensure_properties``: the properties a document of an older release lacks come back."""
import pytest

from airplanedesign.propertyutil import ensure_properties


class FakeObject:
    """The two members ``ensure_properties`` uses."""

    def __init__(self, existing=()):
        self.PropertiesList = list(existing)
        self.declared = []

    def addProperty(self, ptype, name, group, doc):
        self.PropertiesList.append(name)
        self.declared.append((ptype, name, group, doc))
        setattr(self, name, "type default")


SPECS = [
    ("App::PropertyLength", "Chord", "Rib", "Chord"),
    ("App::PropertyBool", "Solid", "Panel", "Solid", True),
    ("App::PropertyAngle", "Twist", "Panel", "Twist", 0),
]


def test_all_the_properties_are_added_to_a_new_object():
    obj = FakeObject()
    assert ensure_properties(obj, SPECS) == ["Chord", "Solid", "Twist"]
    assert [d[1] for d in obj.declared] == ["Chord", "Solid", "Twist"]


def test_a_default_is_applied_only_when_the_spec_has_one():
    obj = FakeObject()
    ensure_properties(obj, SPECS)
    assert obj.Chord == "type default"  # no default in the spec: the type's own
    assert obj.Solid is True and obj.Twist == 0


def test_an_existing_property_is_left_alone():
    obj = FakeObject(existing=["Solid"])
    obj.Solid = False  # the user's value
    assert ensure_properties(obj, SPECS) == ["Chord", "Twist"]
    assert obj.Solid is False


def test_calling_it_again_adds_nothing():
    obj = FakeObject()
    ensure_properties(obj, SPECS)
    assert ensure_properties(obj, SPECS) == []
    assert len(obj.declared) == 3


def test_the_real_proxies_declare_their_properties_in_module_level_specs():
    pytest.importorskip("PySide")  # the proxies import Qt; headless_restore.py covers them in FreeCAD
    from airplanedesign.modules.airPlanePlane import planeObject
    from airplanedesign.modules.airPlaneWing import swpanelObject, wpgroupObject

    assert {s[1] for s in planeObject.PROPERTIES} == {"fuselageLength", "fuselageHeight", "fuselageWidth", "_3viewsFile", "Wings"}
    assert {"RootRib", "TipRib", "PanelLength", "Solid"} <= {s[1] for s in swpanelObject.PROPERTIES}
    assert {s[1] for s in wpgroupObject.PROPERTIES} == {"NberOfPanel", "Rib"}
    for module, proxy in ((planeObject, "Plane"), (swpanelObject, "WingSPanel"), (wpgroupObject, "WPanel")):
        assert callable(getattr(getattr(module, proxy), "onDocumentRestored"))
