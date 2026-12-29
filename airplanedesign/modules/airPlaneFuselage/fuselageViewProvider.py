"""Double-click on a fuselage opens its station table."""

import os

from airplanedesign.paths import ICONS_DIR


class ViewProviderFuselage:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.ViewObject = vobj

    def getIcon(self):
        return os.path.join(ICONS_DIR, "fuselage.svg")

    def doubleClicked(self, vobj):
        from . import fuselagePanel

        fuselagePanel.show(vobj.Object)
        return True

    def dumps(self):
        return None

    def loads(self, state):
        return None


class ViewProviderStructure(ViewProviderFuselage):
    def doubleClicked(self, vobj):
        from . import fuselagePanel

        fuselagePanel.show(vobj.Object.Fuselage, "formers")
        return True
