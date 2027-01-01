"""Frames of the animation of the aircraft wizard (roadmap 0.8.4), for the CHANGELOG.

Run it INSIDE a FreeCAD with its interface, on a dedicated instance (MCP ``execute_python_file``), with ``APD_DEMO_OUT`` set to the folder of the frames (default:
``<temp>/aircraft_demo``). It draws its own three-view sheet of an invented aircraft (original artwork: nothing of someone else's drawing is published), drives
the wizard through every step with the same calls as the tests (the points are fed to the collector, the dialogs are the real ones), takes a picture of the window
and of the floating panels at each point worth showing, and writes ``frame_0000.png`` ... and ``frames.json`` (file, caption, seconds). Then::

    python3 scripts/readme_demo_gif.py FRAMES_DIR docs/images/aircraft-wizard-demo.gif 1280
"""
import json
import os
import sys
import tempfile
import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

CASE = os.environ.get("APD_DEMO_CASE", "demo")  # "demo": the invented aircraft (published); "cap10": the CAP 10B sheet of docs/exemples/planes (someone else's drawing: for private use)
OUT = os.environ.get("APD_DEMO_OUT") or os.path.join(tempfile.gettempdir(), "aircraft_demo" if CASE == "demo" else "aircraft_demo_" + CASE)
os.makedirs(OUT, exist_ok=True)

# what differs from one aircraft to the other, all pixels being those of the SHEET (the sheet is None: the script draws its own)
CASES = {
    "demo": {
        "name": "Demo-1", "description": "A small trainer drawn from its three views", "span": 2000, "sheet": None,
        "assign": "auto",  # by position on the sheet
        "scale": [("top", 365, 70), ("top", 365, 590), ("side", 990, 315), ("side", 1510, 315), ("top", 60, 330), ("top", 700, 330), ("front", 60, 900), ("front", 700, 900)],
        "anchors": [("front", 60, 900), ("front", 300, 905), ("front", 610, 880), ("front", 600, 872)],
        "wing_panels": 1,
        "wing": [("top", 300, 330), ("top", 450, 330), ("top", 330, 70), ("top", 430, 70), ("side", 1250, 330), ("side", 990, 315)],  # the tip trailing edge (430) is a wrong click
        "wing_redo": (3, ("top", 400, 70)),
        "stab": [("top", 610, 330), ("top", 690, 330), ("top", 635, 220), ("top", 680, 220)],
        "fin": [("front", 600, 872), ("front", 690, 872), ("front", 640, 772), ("front", 680, 772)],
    },
    "cap10": {
        "name": "CAP 10B", "description": "Aerobatic two-seater, from a three-view sheet", "span": 8060,
        "sheet": os.path.join(ROOT, "docs", "exemples", "planes", "cap10_3vues.jpg"),
        "assign": {"top": 0, "nose": 2, "profile": 3},  # the proposals, biggest first: the top view, the underside, the nose-on view, the profile
        "scale": [("top", 601, 494), ("top", 601, 2411), ("side", 523, 436), ("side", 2417, 436), ("top", 55, 1447), ("top", 1696, 1447), ("front", 92, 3044), ("front", 1695, 3044)],
        "anchors": [("front", 92, 3044), ("front", 431, 3137), ("front", 1366, 3094), ("front", 1366, 3121)],
        "wing_panels": 2,
        "wing": [("top", 468, 1455), ("top", 823, 1455), ("top", 468, 980), ("top", 820, 980), ("top", 529, 498), ("top", 700, 498), ("side", 1470, 513), ("side", 995, 477), ("side", 523, 433)],  # the tip trailing edge (700) is a wrong click
        "wing_redo": (5, ("top", 670, 498)),
        "stab": [("top", 1347, 1455), ("top", 1536, 1455), ("top", 1373, 1115), ("top", 1493, 1115)],
        "fin": [("front", 1366, 3121), ("front", 1665, 3121), ("front", 1458, 2991), ("front", 1545, 2991)],
    },
}
CFG = CASES[CASE]

# the French catalog of the disk, installed BEFORE the windows are made (a translator installed later changes the text of the standard buttons)
translator = QtCore.QTranslator()
translator.load(os.path.join(ROOT, "freecad", "AirPlaneDesign", "translations", "AirPlaneDesign_fr.qm"))
QtCore.QCoreApplication.installTranslator(translator)

from airplanedesign import live

live.reload()

from airplanedesign.modules.airPlaneAircraft import aircraftWizard as AWZ
from airplanedesign.modules.airPlanePlans import planScale as PS
from airplanedesign.modules.airPlanePlans import sheetCut as SC
from airplanedesign.modules.airPlanePlans import sheetWizard as SW

frames = []


def pump(n=6, pause=0.03):
    for _ in range(n):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()
        time.sleep(pause)


def settle(view):
    camera = view.getViewer().getSoRenderManager().getCamera()
    last, still = None, 0
    for _ in range(100):
        pump(2)
        state = (tuple(camera.position.getValue().getValue()), float(camera.height.getValue()) if hasattr(camera, "height") else 0.0)
        still = still + 1 if state == last else 0
        last = state
        if still >= 3:
            return


def snap(caption, seconds=1.4):
    """The main window with the floating windows of the wizard on it (the screen itself is never captured, only our own windows)."""
    mw = FreeCADGui.getMainWindow()
    base = mw.grab()
    origin = mw.mapToGlobal(QtCore.QPoint(0, 0))
    painter = QtGui.QPainter(base)
    windows = []
    for w in QtWidgets.QApplication.topLevelWidgets():
        if w is mw or not w.isVisible() or isinstance(w, QtWidgets.QDockWidget) or not (isinstance(w, QtWidgets.QDialog) or w.windowFlags() & QtCore.Qt.Tool):
            continue
        windows.append(w)
    windows.sort(key=lambda w: 1 if (w.windowFlags() & QtCore.Qt.Tool and not isinstance(w, QtWidgets.QDialog)) else 0)  # the guide panel on top
    for w in windows:
        pos = w.mapToGlobal(QtCore.QPoint(0, 0)) - origin
        painter.drawPixmap(pos, w.grab())
    painter.end()
    name = "frame_%04d.png" % len(frames)
    base.save(os.path.join(OUT, name))
    frames.append({"file": name, "caption": caption, "seconds": seconds})


# ------------------------------------------------------------------ the sheet: an invented aircraft, three views, nose to the left
def drawSheet(path):
    image = QtGui.QImage(1600, 1100, QtGui.QImage.Format_RGB32)
    image.fill(QtGui.QColor(255, 255, 255))
    p = QtGui.QPainter(image)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    ink, fill, wing = QtGui.QColor(30, 30, 30), QtGui.QColor(225, 232, 245), QtGui.QColor(205, 220, 240)
    p.setPen(QtGui.QPen(ink, 3))

    def poly(points, colour):
        p.setBrush(colour)
        p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(*q) for q in points]))

    # top view: the fuselage, the wing (root chord 150 px, tip chord 70 px, span 520 px, a little sweep), the stabiliser
    p.setBrush(fill)
    p.drawEllipse(QtCore.QRectF(60, 302, 640, 56))
    poly([(300, 330), (450, 330), (400, 70), (330, 70)], wing)
    poly([(300, 330), (450, 330), (400, 590), (330, 590)], wing)
    poly([(610, 330), (690, 330), (680, 220), (635, 220)], wing)
    poly([(610, 330), (690, 330), (680, 440), (635, 440)], wing)
    # nose-on view: the fuselage, the wing with a little dihedral, the stabiliser, the fin
    cx, cy = 1250, 330
    p.setBrush(fill)
    p.drawEllipse(QtCore.QRectF(cx - 28, cy - 28, 56, 56))
    poly([(cx - 28, cy + 6), (cx - 260, cy - 9), (cx - 260, cy - 3), (cx - 28, cy + 14)], wing)
    poly([(cx + 28, cy + 6), (cx + 260, cy - 9), (cx + 260, cy - 3), (cx + 28, cy + 14)], wing)
    poly([(cx - 8, cy - 28), (cx + 8, cy - 28), (cx + 4, cy - 128), (cx - 4, cy - 128)], wing)
    p.drawLine(cx - 110, cy - 38, cx + 110, cy - 38)
    # profile: the fin and the stabiliser first (their foot is inside the fuselage, so the sheet has ONE block here), then the fuselage and the wing edge-on
    poly([(600, 895), (690, 895), (680, 772), (640, 772)], wing)
    p.drawLine(610, 880, 690, 880)
    p.setBrush(fill)
    p.drawEllipse(QtCore.QRectF(60, 872, 640, 56))
    poly([(300, 905), (450, 905), (450, 912), (300, 914)], wing)
    p.setPen(QtGui.QPen(QtGui.QColor(120, 120, 120), 1))
    p.drawText(1300, 1050, "DEMO-1 (original drawing)")
    p.end()
    image.save(path)


folder = tempfile.mkdtemp(prefix="apd_demo_aircraft_")
SHEET = CFG["sheet"] or os.path.join(folder, "demo1_three_views.png")
if CFG["sheet"] is None:
    drawSheet(SHEET)

for name in list(FreeCAD.listDocuments()):
    if name.startswith("APD_WIZARD_DEMO"):
        FreeCAD.closeDocument(name)
hidden_docks = []  # the Wing panel of the user's session is not part of the story: hidden during the shots, shown again at the end
for dock in FreeCADGui.getMainWindow().findChildren(QtWidgets.QDockWidget):
    if dock.isVisible() and dock.windowTitle() in ("Aile", "Wing", "Wing panel", "Panneau d'aile"):
        dock.hide()
        hidden_docks.append(dock)
doc = FreeCAD.newDocument("APD_WIZARD_DEMO")
FreeCADGui.setActiveDocument(doc.Name)
mw = FreeCADGui.getMainWindow()
view = FreeCADGui.ActiveDocument.ActiveView
view.viewIsometric()
view.fitAll()
settle(view)

try:
    # ---------------------------------------------------------------- page 1
    wizard = AWZ.makeWizard(doc, mw)
    wizard.quiet = True
    wizard.show()
    pump(8)
    wizard.nameEdit.setText(CFG["name"])
    wizard.descriptionEdit.setPlainText(CFG["description"])
    wizard.spanSpin.setValue(CFG["span"])
    wizard.profileEdits["wing"].setText("NACA 2412")
    wizard.profileEdits["stabiliser"].setText("NACA 0009")
    wizard.profileEdits["fin"].setText("NACA 0009")
    pump(4)
    snap("1. L'avion : nom, envergure, profils, empennage  /  The aircraft: name, span, profiles, tail", 2.2)
    wizard.vtail.setChecked(True)
    pump(3)
    snap("Empennage en V possible (angle réglable)  /  A V tail is possible (adjustable angle)", 1.4)
    wizard.conventional.setChecked(True)
    help_window = wizard.showHelp()
    pump(5)
    snap("Un bouton Aide sur chaque page  /  A Help button on every page", 1.8)
    help_window.close()
    pump(3)
    wizard.validateCurrentPage()
    wizard.next()
    pump(6)
    snap("2. Les trois vues (facultatif)  /  The three views (optional): the next step is announced", 2.4)

    # ---------------------------------------------------------------- a. cut the sheet
    plane = wizard.plane()
    wizard.hide()
    dialog = SW.makeDialog(SHEET, mw)
    dialog.show()
    pump(10)
    snap("a. Découper la planche trois vues  /  Cut the three-view sheet", 1.6)
    dialog.suggest()
    pump(5)
    snap("Les rectangles trouvés sont numérotés  /  The rectangles found are numbered", 1.8)
    proposals = dialog.proposed
    if CFG["assign"] == "auto":
        by_y = sorted(range(len(proposals)), key=lambda i: proposals[i][1])
        top_i = min(by_y[:2], key=lambda i: proposals[i][0])
        nose_i = max(by_y[:2], key=lambda i: proposals[i][0])
        profile_i = by_y[-1]
    else:
        top_i, nose_i, profile_i = CFG["assign"]["top"], CFG["assign"]["nose"], CFG["assign"]["profile"]
    dialog.useProposal("top", top_i + 1)
    dialog.useProposal("nose", nose_i + 1)
    dialog.useProposal("profile", profile_i + 1)
    pump(5)
    snap("Un rectangle par vue ; rotation, miroir  /  One rectangle per view; rotation, mirror", 2.4)
    dialog.checked.setChecked(True)
    pump(3)
    snap("On vérifie les aperçus puis on ajoute les plans  /  Check the previews, then add the plans", 1.6)
    cuts = dialog.cuts()
    dialog.close()
    pump(3)
    SC.addSheetPlans(doc, plane, SHEET, cuts)
    doc.recompute()
    wizard._mark("sheet")
    wizard.show()
    plans = wizard.plans()
    for plan in plans.values():
        plan.ViewObject.Transparency = 55
    view.viewTop()
    view.fitAll()
    settle(view)
    pump(6)
    snap("Les trois plans sont dans l'arbre de l'avion  /  The three plans are in the tree of the aircraft", 2.0)

    # pixel positions of the DRAWING (sheet pixels) -> world points of the plans (the offset of each cut removed)
    boxes = {"top": cuts["top"][0], "side": cuts["nose"][0], "front": cuts["profile"][0]}

    def P(view_name, x, y):
        return PS.worldOf(plans[view_name], (x - boxes[view_name][0], y - boxes[view_name][1]))

    def run(key, steps, finish, pixels, pause_frames):
        """Collect the points of a step (the wizard hides itself); ``pause_frames``: {number of points entered: (caption, seconds)} to photograph."""
        wizard._run(steps, finish, key)
        pump(5)
        collector = wizard.collector
        points = [P(v, x, y) for (v, x, y) in pixels]
        if 0 in pause_frames:
            snap(*pause_frames[0])
        for i, point in enumerate(points, 1):
            collector.feed([point])
            pump(3)
            if i in pause_frames:
                snap(*pause_frames[i])
        return collector

    # ---------------------------------------------------------------- b. scale
    cal = AWZ.calibrationSteps(wizard)
    collector = run("scale", cal, lambda pts: AWZ.calibrationApply(wizard, cal, pts),
                    CFG["scale"],
                    {0: ("b. Mettre à l'échelle : un panneau dit quel point saisir  /  Scale: a panel says which point to click", 2.4),
                     2: ("Les bouts d'aile donnent l'échelle  /  The wing tips set the scale", 2.0),
                     8: ("Tout est saisi : on peut refaire un point, puis Valider  /  All entered: redo a point, then Validate", 2.4)})
    collector.validate()
    pump(6)
    snap("Les plans sont à l'échelle (appliquée à la validation)  /  The plans are scaled (applied on Validate)", 1.8)

    # ---------------------------------------------------------------- c. main points
    anc = AWZ.anchorSteps(wizard)
    collector = run("points", anc, lambda pts: AWZ.anchorApply(wizard, anc, pts),
                    CFG["anchors"],
                    {2: ("c. Points principaux sur le profil  /  Main points on the profile", 2.4)})
    collector.validate()
    pump(5)

    # ---------------------------------------------------------------- d. wing shape, with a point redone
    panels = CFG["wing_panels"]
    steps = AWZ.planformSteps(wizard, "wing", panels)
    collector = run("wing", steps, lambda pts: AWZ.planformApply(wizard, "wing", panels, steps, pts), CFG["wing"],
                    {4: ("d. Forme de l'aile : bord d'attaque puis de fuite  /  Wing shape: leading then trailing edge", 2.4)})
    redo_index, redo_pixel = CFG["wing_redo"]
    collector.guide._select(redo_index)
    pump(4)
    snap("Un point faux ? On le clique dans la liste pour le refaire  /  A wrong point? Click it in the list to redo it", 2.6)
    collector.feed([P(*redo_pixel)])
    pump(4)
    snap("Corrigé : on revient au point où l'on en était  /  Corrected: back to where it was", 1.8)
    collector.validate()
    pump(5)

    # ---------------------------------------------------------------- e, f. tail
    stab = AWZ.planformSteps(wizard, "stabiliser", 1)
    collector = run("tail", stab, lambda pts: AWZ.planformApply(wizard, "stabiliser", 1, stab, pts),
                    CFG["stab"],
                    {2: ("e. Forme du stabilisateur (même principe)  /  Stabiliser shape (same way)", 1.8)})
    collector.validate()
    pump(4)
    fin = AWZ.planformSteps(wizard, "fin", 1)
    collector = run("fin", fin, lambda pts: AWZ.planformApply(wizard, "fin", 1, fin, pts),
                    CFG["fin"],
                    {2: ("f. Forme de la dérive, relevée sur le profil  /  Fin shape, read on the profile", 1.8)})
    collector.validate()
    pump(6)
    snap("Toutes les étapes sont faites  /  All the steps are done", 2.0)

    # ---------------------------------------------------------------- page 3 and the aircraft
    wizard.next()  # page 3 (a second next() on the last page is the Finish button: it would build the aircraft)
    pump(6)
    snap("3. La génération : un résumé  /  The generation: a summary", 2.6)
    result = wizard.build()
    doc.recompute()
    wizard.close()
    pump(6)
    for plan in plans.values():
        plan.ViewObject.Transparency = 75
    view.viewTop()
    view.fitAll()
    settle(view)
    snap("L'avion est généré, chaque surface dans son repère  /  Generated: each surface in its own frame", 2.4)
    view.viewIsometric()
    view.fitAll()
    settle(view)
    snap("Un Ctrl+Z défait tout ; Modifier l'avion rouvre l'assistant  /  One Ctrl+Z undoes it all", 3.0)
finally:
    json.dump(frames, open(os.path.join(OUT, "frames.json"), "w"), indent=1)
    print("frames:", len(frames), "->", OUT, flush=True)
    QtCore.QCoreApplication.removeTranslator(translator)
    for dock in hidden_docks:
        dock.show()
    for name in list(FreeCAD.listDocuments()):
        if name.startswith("APD_WIZARD_DEMO"):
            FreeCAD.closeDocument(name)
