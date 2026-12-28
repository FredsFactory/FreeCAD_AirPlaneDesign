"""Run with ``freecadcmd`` (separate process). Roadmap step 7.6: *Save as .dat...* in the rib editor.

* the profile shown (NACA or .dat) is written as a Selig file that reads back to the same points;
* a rib built on that file has the profile it was saved from;
* cancelling writes nothing; a wrong profile or a place that cannot be written is reported, not raised;
* the profile list finds the saved files.

Uses an offscreen Qt. Prints ``ALL OK``."""
import os
import sys
import tempfile
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
import locale

locale.setlocale(locale.LC_NUMERIC, "C")  # a QApplication applies the machine's decimal comma

import airplanedesign.modules.airPlaneRib.ribEditor as RE
import airplanedesign.modules.airPlaneRib.ribProfile as RP
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign.core import profile as core
from airplanedesign.core.airfoil_dat import read_dat_file

failures = []
messages = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def flat(points):
    return [v for p in points for v in p]


def close(a, b, tol=6e-7):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(flat(a), flat(b)))


def run():
    folder = tempfile.mkdtemp()
    RE.user_profile_dir = lambda: os.path.join(folder, "user-profiles")  # the editor's folder of saved profiles
    chosen = {"path": ""}
    real_save = QtWidgets.QFileDialog.getSaveFileName
    QtWidgets.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (chosen["path"], ""))
    real_warning = QtWidgets.QMessageBox.warning
    QtWidgets.QMessageBox.warning = staticmethod(lambda parent, title, text, *a, **k: messages.append((title, text)))
    try:
        doc = FreeCAD.newDocument("save_dat")
        wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 1}], profile="NACA 4412")
        doc.recompute()
        rib = wing.WingPanels[0].Ribs[0]
        editor = RE.RibEditor(rib)
        panel = editor.panel
        spec = panel.spec()
        original = core.points(spec)
        check("the editor shows the NACA 4412 of the rib", spec["source"] == "naca" and spec["naca"] == "4412", spec["naca"])

        # ---- save the NACA profile
        chosen["path"] = os.path.join(folder, "user-profiles", "naca-4412")  # no extension: .dat is added
        saved = panel.saveDat()
        check("Save as .dat writes the file (the extension is added)", saved == chosen["path"] + ".dat" and os.path.isfile(saved), saved)
        text = open(saved, encoding="utf-8").read().splitlines()
        check("the first line is the name of the profile", text[0] == "NACA 4412", text[:1])
        read, _ignored = read_dat_file(saved)
        check("it reads back to the points of the profile shown", close(read, original), (len(read), len(original)))
        check("the profile list now finds it", any(label == "naca-4412" and path == saved for label, path in panel._profiles),
              [label for label, _p in panel._profiles][:5])

        # ---- a rib on that file has that profile
        other = wing.WingPanels[0].Ribs[-1]
        file_spec = dict(RP.specOfRib(other), source="dat", dat=saved, naca="2412")
        RP.apply(other, file_spec, "rib", chord=False)
        doc.recompute()
        check("a rib built on the saved file has the profile it was saved from",
              other.NacaProfil == "" and close([(v.x, v.z) for v in other.Coordinates], original), (other.NacaProfil, len(other.Coordinates)))

        # ---- save a .dat profile again (another name): same points
        panel.loadSpec(RP.specOfRib(other))
        chosen["path"] = os.path.join(folder, "copy.dat")
        copy = panel.saveDat()
        check("saving a .dat profile writes the same points under the name of the file",
              copy == chosen["path"] and close(read_dat_file(copy)[0], original)
              and open(copy, encoding="utf-8").read().splitlines()[0] == "naca-4412", copy)

        # ---- cancel
        chosen["path"] = ""
        before = sorted(os.listdir(folder))
        check("cancelling the file dialog writes nothing and says nothing",
              panel.saveDat() is None and sorted(os.listdir(folder)) == before and not messages, messages)

        # ---- a wrong profile
        panel.loadSpec(dict(RP.specOfRib(rib), source="naca", naca="99"))
        chosen["path"] = os.path.join(folder, "never.dat")
        check("a wrong profile is reported, not written",
              panel.saveDat() is None and not os.path.exists(chosen["path"]) and len(messages) == 1, messages)

        # ---- a place that cannot be written
        panel.loadSpec(RP.specOfRib(rib))
        blocker = os.path.join(folder, "a-file")
        open(blocker, "w").close()
        chosen["path"] = os.path.join(blocker, "inside.dat")  # a folder cannot be made under a file
        check("a place that cannot be written is reported, not raised", panel.saveDat() is None and len(messages) == 2, messages)
        FreeCAD.closeDocument(doc.Name)
    finally:
        QtWidgets.QFileDialog.getSaveFileName = real_save
        QtWidgets.QMessageBox.warning = real_warning


try:
    run()
except Exception:
    traceback.print_exc()
    print("FAILED: exception", flush=True)
    sys.exit(1)

if failures:
    print("FAILED:", failures, flush=True)
    sys.exit(1)
print("ALL OK", flush=True)
