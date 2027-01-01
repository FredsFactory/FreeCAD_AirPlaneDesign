"""The polar dialog of the rib editor (roadmap 8.5), without a screen. The solver is a slow fake one, so that progress
and cancelling can be followed; the real engine is covered by headless_analysis.py."""
import os
import tempfile
import textwrap
import time

import FreeCAD
from PySide import QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

fake = tempfile.mkdtemp()
os.makedirs(os.path.join(fake, "flexfoil"))
with open(os.path.join(fake, "flexfoil", "__init__.py"), "w") as out:
    out.write(textwrap.dedent('''
        import time

        class _Point:
            def __init__(self, alpha):
                self.alpha, self.converged = alpha, alpha != 2.0
                self.cl, self.cd, self.cm = 0.1 * alpha, 0.01 + alpha * alpha * 1e-4, -0.05
                self.x_tr_upper, self.x_tr_lower = 0.3, 0.9

        class _Foil:
            def polar(self, alpha, Re, mach, ncrit, store):
                time.sleep(0.3)
                return type("P", (), {"results": [_Point(a) for a in alpha]})()

        def from_coordinates(x, y):
            return _Foil()
    '''))
os.environ["AIRPLANEDESIGN_FLEXFOIL_DIR"] = fake

from airplanedesign.analysis import polarDialog as P  # noqa: E402
from airplanedesign.modules.airPlaneRib import ribEditor as R  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, "" if ok else detail))
    if not ok:
        failures.append(name)


def wait(condition, seconds=20):
    end = time.time() + seconds
    while not condition() and time.time() < end:
        app.processEvents()
        time.sleep(0.02)
    return condition()


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
doc = FreeCAD.openDocument(os.path.join(ROOT, "examples", "Ribs-example.FCStd"))
doc.recompute()
rib = next(o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib")

editor = R.RibEditor(rib)
button = editor.findChild(QtWidgets.QPushButton, "polarButton")
check("the rib editor has a Polar button", button is not None)

dialog = P.PolarDialog(editor.form.panel.spec(), parent=editor)
check("the Reynolds number follows the chord and the speed",
      abs(dialog.reynoldsSpin.value() - float(rib.Chord) / 1000.0 * dialog.speedSpin.value() / 1.46e-5) < 1.0, dialog.reynoldsSpin.value())
dialog.startSpin.setValue(0.0)
dialog.endSpin.setValue(11.0)
dialog.stepSpin.setValue(1.0)
seen = []
dialog.progress.valueChanged.connect(seen.append)
dialog.compute()
check("while it computes, only Cancel is available", not dialog.computeButton.isEnabled() and dialog.cancelButton.isEnabled())
check("the calculation ends", wait(lambda: not dialog.running()))
check("the progress advanced by packets", [v for v in seen if v] == [4, 8, 12], seen)
check("the table holds the converged points", dialog.table.rowCount() == 11, dialog.table.rowCount())
check("the angle that did not converge is said", "2" in dialog.status.text(), dialog.status.text())
check("the curve holds the same points", len(dialog.plot.points) == 11)
check("the curve can be drawn", not dialog.plot.grab().isNull())
check("Compute is available again", dialog.computeButton.isEnabled() and not dialog.cancelButton.isEnabled())

dialog.compute()
wait(lambda: dialog.progress.value() > 0)
dialog.cancel()
check("cancel stops the solver", wait(lambda: not dialog.running(), 5))
check("cancel keeps the points already computed and says so", 0 < dialog.table.rowCount() < 11 and dialog.computeButton.isEnabled(),
      (dialog.table.rowCount(), dialog.status.text()))

dialog.compute()
dialog.reject()
check("closing the dialog stops the solver", wait(lambda: not dialog.running(), 5))

os.environ["AIRPLANEDESIGN_FLEXFOIL_DIR"] = os.path.join(fake, "none")
dialog.compute()
check("without the engine the dialog says where to put it", not dialog.running() and "FlexFoil" in dialog.status.text(), dialog.status.text())
check("the analysis did not touch the document", doc.UndoCount == 0 and not [o.Name for o in doc.Objects if "Invalid" in o.State])
FreeCAD.closeDocument(doc.Name)
print("PASS" if not failures else "FAIL %d check(s)" % len(failures))
