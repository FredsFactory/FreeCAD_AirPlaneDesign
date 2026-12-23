"""Command proxies: a command registered twice must run the latest code."""
import sys

import airplanedesign.live as live


class _Cmd:
    def __init__(self, tag):
        self.tag = tag
        self.calls = []

    def GetResources(self):
        return {"MenuText": self.tag}

    def Activated(self, *args):
        self.calls.append(args)
        return self.tag


def test_second_registration_replaces_behaviour_but_registers_once():
    gui = sys.modules["FreeCADGui"]
    gui.addCommand.reset_mock()
    live._registry.pop("t_cmd", None)
    live._proxied.discard("t_cmd")

    live.register("t_cmd", _Cmd("old"))
    live.register("t_cmd", _Cmd("new"))

    assert gui.addCommand.call_count == 1  # FreeCAD never sees the second one
    name, proxy = gui.addCommand.call_args[0]
    assert name == "t_cmd"
    assert proxy.Activated() == "new"
    assert proxy.GetResources() == {"MenuText": "new"}
    assert proxy.IsActive() is True  # command without IsActive: always active


def test_purge_keeps_the_registry_and_drops_the_rest():
    import airplanedesign.core.naca  # noqa: F401  (make sure one is loaded)

    live.purge_modules()
    assert "airplanedesign.live" in sys.modules
    assert "airplanedesign" in sys.modules
    assert "airplanedesign.core.naca" not in sys.modules
    import airplanedesign.core.naca  # re-importable from the files  # noqa: F401,F811


def test_purge_also_forgets_the_attribute_the_parent_package_keeps():
    """``from airplanedesign import automation`` reads the attribute of the package, not ``sys.modules``: a purge that
    left it would hand back the old module after a reload."""
    import airplanedesign
    from airplanedesign import automation as old  # noqa: F401

    assert hasattr(airplanedesign, "automation")
    live.purge_modules()
    assert not hasattr(airplanedesign, "automation")
    from airplanedesign import automation as fresh

    assert fresh is sys.modules["airplanedesign.automation"]


def test_command_module_list_matches_the_toolbar():
    names = [c for _m, c in live.COMMAND_MODULES]
    assert names[0] == "airPlaneDesignPlane" and len(names) == len(set(names)) == 11


def test_registry_is_shared_by_every_copy_of_the_module():
    """A copy of the module (re-imported after sys.modules was cleared) must
    refresh the same registry the already registered proxies read."""
    import importlib

    live._registry.pop("t_shared", None)
    live._proxied.add("t_shared")  # pretend FreeCAD already has its proxy
    live.register("t_shared", _Cmd("first"))

    copy = importlib.reload(live)  # a second execution of the module body
    assert copy._registry is live._registry
    copy.register("t_shared", _Cmd("second"))
    assert live._registry["t_shared"].tag == "second"


def test_reload_registers_the_reload_command_itself():
    live._registry.pop("airPlaneDesignReloadCode", None)
    live.reload()  # command modules fail to import under the fakes: that is fine
    assert "airPlaneDesignReloadCode" in live._registry
