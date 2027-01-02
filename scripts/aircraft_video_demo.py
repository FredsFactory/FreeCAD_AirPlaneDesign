"""Demonstration played live in FreeCAD, to be filmed with the screen recorder of the system (on macOS: Cmd+Shift+5).

An invented aircraft (drawn by the script) is made with the wizard, spinner and fuselage outlines included; then its wing and its fuselage
are changed (ribs, wing key, comb, lightening, control surfaces), a former is added and slid, and a hatch and a canopy are put on. Captions are shown at the bottom of the window.

Run it INSIDE a FreeCAD with its interface, on a dedicated instance or with no other document open (MCP ``execute_python_file``).
``APD_DEMO_SPEED`` divides the pauses (10 for a rehearsal); ``APD_DEMO_OUT`` is the folder of the commentary (default:
``~/Movies/AirPlaneDesign-demo``): what is shown and done, with its time, in French and English, as a table (``commentary.md``) and as
subtitles (``commentary.fr.srt``, ``commentary.en.srt``). The times count from the first caption. The document is left open at the end."""
import os
import sys
import tempfile
import time

import FreeCAD
import FreeCADGui
import Part
from PySide import QtCore, QtGui, QtWidgets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

SPEED = float(os.environ.get("APD_DEMO_SPEED", "1"))
OUT = os.environ.get("APD_DEMO_OUT") or os.path.join(os.path.expanduser("~"), "Movies", "AirPlaneDesign-demo")
NAME = "APD_VIDEO_DEMO"
FINAL_VIEW = (0.4551, -0.2542, -0.4020, 0.7527)  # the camera of the last picture: three quarters from the front left, a little from above

translator = QtCore.QTranslator()
translator.load(os.path.join(ROOT, "freecad", "AirPlaneDesign", "translations", "AirPlaneDesign_fr.qm"))
QtCore.QCoreApplication.installTranslator(translator)

from airplanedesign import live

live.reload()

from airplanedesign import automation as A
from airplanedesign.modules.airPlaneAircraft import aircraftWizard as AWZ
from airplanedesign.modules.airPlaneFuselage import fuselageHandles as FH
from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO
from airplanedesign.modules.airPlaneFuselage import fuselagePanel as FD
from airplanedesign.modules.airPlaneFuselage import fuselageStructure as FS
from airplanedesign.modules.airPlanePlans import planScale as PS
from airplanedesign.modules.airPlanePlans import sheetCut as SC
from airplanedesign.modules.airPlanePlans import sheetWizard as SW
from airplanedesign.modules.airPlaneWing import wingDock as WD
from airplanedesign.modules.airPlaneWing import panelEdit as PE
from airplanedesign.modules.airPlaneWing import wingHandles as WH

problems = []
log = []  # (seconds from the first caption, "caption" or "action", French, English)
started = []
mw = FreeCADGui.getMainWindow()


pace = [1.0]  # more than 1: slower (the wizard of the beginning)


def wait(seconds=0.0):
    """Let the window live for ``seconds``."""
    end = time.time() + seconds * pace[0] / SPEED
    while True:
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()
        if time.time() >= end:
            return
        time.sleep(0.02)


CAPTION_STRIP = 150  # height kept free at the bottom of the window for the captions


def bottomLeft(window):
    """Put the main window of the wizard at the bottom left of FreeCAD, above the captions, so that the aircraft stays in sight."""
    QtWidgets.QApplication.processEvents()
    frame = window.frameGeometry()
    start = mw.mapToGlobal(QtCore.QPoint(0, 0))
    window.move(start.x() + 20, max(start.y(), start.y() + mw.height() - frame.height() - CAPTION_STRIP))
    QtWidgets.QApplication.processEvents()


banner = QtWidgets.QLabel(mw, QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint
                          | QtCore.Qt.WindowDoesNotAcceptFocus | QtCore.Qt.WindowTransparentForInput)
banner.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
banner.setAttribute(QtCore.Qt.WA_TranslucentBackground)
banner.setAttribute(QtCore.Qt.WA_MacAlwaysShowToolWindow)
banner.setObjectName("apd_video_caption")
banner.setAlignment(QtCore.Qt.AlignCenter)
banner.setWordWrap(True)
banner.setStyleSheet("background: rgba(20, 30, 50, 225); color: white; font-size: 20px; padding: 10px; border-radius: 8px;")


def note(french, english, kind="action"):
    """Keep what happens, with its time."""
    if not started:
        started.append(time.time())
    log.append((time.time() - started[0], kind, french, english))


def say(french, english, seconds=2.5):
    note(french, english, "caption")
    start = mw.mapToGlobal(QtCore.QPoint(0, 0))
    width = int(mw.width() * 0.6)
    banner.setFixedWidth(width)
    banner.setText("%s\n%s" % (french, english))
    banner.adjustSize()
    banner.move(start.x() + (mw.width() - width) // 2, start.y() + mw.height() - banner.height() - 40)
    banner.show()
    banner.raise_()
    wait(seconds)


def clock(seconds, comma=False):
    whole, ms = divmod(int(round(seconds * 1000)), 1000)
    text = "%02d:%02d:%02d" % (whole // 3600, whole // 60 % 60, whole % 60)
    return "%s,%03d" % (text, ms) if comma else text


def writeCommentary():
    """The table of everything noted, and the subtitles: each caption lasts until the next one."""
    os.makedirs(OUT, exist_ok=True)
    rows = ["# AirPlaneDesign — vidéo de démonstration / demonstration video", "", "| Temps / Time | Type | Français | English |", "|---|---|---|---|"]
    rows += ["| %s | %s | %s | %s |" % (clock(t), {"caption": "légende / caption", "action": "action"}[k], fr, en) for t, k, fr, en in log]
    with open(os.path.join(OUT, "commentary.md"), "w", encoding="utf-8") as stream:
        stream.write("\n".join(rows) + "\n")
    captions = [(t, fr, en) for t, k, fr, en in log if k == "caption"]
    for language, column in (("fr", 1), ("en", 2)):
        with open(os.path.join(OUT, "commentary.%s.srt" % language), "w", encoding="utf-8") as stream:
            for i, entry in enumerate(captions):
                end = captions[i + 1][0] if i + 1 < len(captions) else entry[0] + 5.0
                stream.write("%d\n%s --> %s\n%s\n\n" % (i + 1, clock(entry[0], True), clock(end, True), entry[column]))


def done(answer, french, english):
    note(french, english)
    if not answer.get("ok") or answer.get("invalid"):
        problems.append("%s: %s" % (english, answer.get("error") or answer.get("invalid")))
    return answer


def step(what, action):
    """One part of the story; a failure is noted and the story goes on."""
    try:
        action()
    except Exception as exc:  # noqa: BLE001
        problems.append("%s: %s" % (what, exc))
        FreeCAD.Console.PrintError("%s: %s\n" % (what, exc))


# ------------------------------------------------------------------ the sheet: an invented aircraft, three views, nose to the left
def body_half(x):
    """Half height of the fuselage of the drawing at the pixel column ``x``."""
    return 28.0 * max(0.0, 1.0 - ((x - 380.0) / 320.0) ** 2) ** 0.5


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

    p.setBrush(fill)  # top view
    p.drawEllipse(QtCore.QRectF(60, 302, 640, 56))
    poly([(300, 330), (450, 330), (400, 70), (330, 70)], wing)
    poly([(300, 330), (450, 330), (400, 590), (330, 590)], wing)
    poly([(610, 330), (690, 330), (680, 220), (635, 220)], wing)
    poly([(610, 330), (690, 330), (680, 440), (635, 440)], wing)
    cx, cy = 1250, 330  # nose-on view
    p.setBrush(fill)
    p.drawEllipse(QtCore.QRectF(cx - 28, cy - 28, 56, 56))
    poly([(cx - 28, cy + 6), (cx - 260, cy - 9), (cx - 260, cy - 3), (cx - 28, cy + 14)], wing)
    poly([(cx + 28, cy + 6), (cx + 260, cy - 9), (cx + 260, cy - 3), (cx + 28, cy + 14)], wing)
    poly([(cx - 8, cy - 28), (cx + 8, cy - 28), (cx + 4, cy - 128), (cx - 4, cy - 128)], wing)
    p.drawLine(cx - 110, cy - 38, cx + 110, cy - 38)
    poly([(600, 895), (690, 895), (680, 772), (640, 772)], wing)  # profile
    p.drawLine(610, 880, 690, 880)
    p.setBrush(fill)
    p.drawEllipse(QtCore.QRectF(60, 872, 640, 56))
    poly([(300, 905), (450, 905), (450, 912), (300, 914)], wing)
    for x, y in ((100, 900), (100, 330)):  # the back of the spinner
        p.drawLine(QtCore.QPointF(x, y - body_half(x)), QtCore.QPointF(x, y + body_half(x)))
    p.setPen(QtGui.QPen(QtGui.QColor(120, 120, 120), 1))
    p.drawText(1300, 1050, "DEMO-1 (original drawing)")
    p.end()
    image.save(path)


SHEET = os.path.join(tempfile.mkdtemp(prefix="apd_video_"), "demo1_three_views.png")
drawSheet(SHEET)

for name in list(FreeCAD.listDocuments()):
    if name.startswith(NAME):
        FreeCAD.closeDocument(name)
others = list(FreeCAD.listDocuments())
if others:
    print("WARNING: other documents are open and will show in the tree of the film:", ", ".join(others), flush=True)

balls = WH.shown(), FH.shown()
wizard = None
doc = FreeCAD.newDocument(NAME)
doc.UndoMode = 1
FreeCADGui.setActiveDocument(doc.Name)
view = FreeCADGui.ActiveDocument.ActiveView


def look(direction="iso"):
    {"iso": view.viewIsometric, "top": view.viewTop, "side": view.viewFront}[direction]()
    view.fitAll()
    wait(0.8)


def feed(collector, points, pace=0.35):
    for i, point in enumerate(points, 1):
        collector.feed([point])
        note("Point %d sur %d saisi" % (i, len(collector.steps)), "Point %d of %d entered" % (i, len(collector.steps)))
        wait(pace)


def turnCamera(degrees, seconds):
    """Turn the camera about the middle of what is shown. The frame is set once (fitting it at each step makes the picture tremble), and the
    angle follows the clock, so a slow frame does not slow the turn."""
    view.fitAll()
    wait(0.3)
    camera = view.getCameraNode()
    start = view.getCameraOrientation()
    place = FreeCAD.Vector(*camera.position.getValue().getValue())
    middle = place + start.multVec(FreeCAD.Vector(0, 0, -1)) * camera.focalDistance.getValue()
    if hasattr(camera, "height"):
        camera.height.setValue(camera.height.getValue() * 1.15)  # room for the aircraft seen from every side
    offset, long = place - middle, seconds / SPEED
    begun = time.time()
    while True:
        share = min((time.time() - begun) / long, 1.0)
        turn = FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), degrees * share * share * (3.0 - 2.0 * share))  # starts and stops gently
        where = middle + turn.multVec(offset)
        camera.position.setValue(where.x, where.y, where.z)
        camera.orientation.setValue(*turn.multiply(start).Q)
        QtWidgets.QApplication.processEvents()
        view.redraw()
        if share >= 1.0:
            return
        time.sleep(0.005)


def handles(visible):
    """Tick or untick "Handles" in the panel, where the film shows it, and draw the view accordingly: the setting alone redraws nothing."""
    WH.setShown(visible)
    FH.setShown(visible)
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        for page in (dock, getattr(dock, "fuselagePanel", None)):
            box = getattr(page, "legend", None)
            if box is not None:
                box.setChecked(visible)
    if not visible:
        WH.clear()
        FH.clear()
    QtWidgets.QApplication.processEvents()


def orbit(degrees=360, seconds=9.0, last=False):
    """Turn around the aircraft with nothing but the aircraft: no handles, nothing selected."""
    FreeCADGui.Selection.clearSelection()
    handles(False)
    note("Les poignées sont décochées", "The handles are unticked")
    wait(1.0)
    try:
        turnCamera(degrees, seconds)
    finally:
        if not last:  # the film ends on the aircraft alone; the settings of the user are put back without drawing them
            handles(True)


def lookAtWing(wing):
    """Isometric view, then closer until the modelled half of ``wing``, its ribs, fills the picture."""
    view.setAnimationEnabled(False)
    try:
        view.viewIsometric()
        view.fitAll()
        QtWidgets.QApplication.processEvents()
        camera = view.getCameraNode()
        turn = view.getCameraOrientation()
        right, up, ahead = (turn.multVec(FreeCAD.Vector(*v)) for v in ((1, 0, 0), (0, 1, 0), (0, 0, -1)))
        frame = wing.getParentGeoFeatureGroup()
        place = frame.getGlobalPlacement() if frame is not None else FreeCAD.Placement()
        ribs = [doc.getObject(r["name"]) for panel in A.list_panels(wing.Name, document=doc.Name)["panels"] for r in panel["ribs"]]
        corners = []
        for rib in ribs:
            box = rib.Shape.BoundBox
            corners += [place.multVec(FreeCAD.Vector(x, y, z)) for x in (box.XMin, box.XMax) for y in (box.YMin, box.YMax) for z in (box.ZMin, box.ZMax)]
        across, upward = [c.dot(right) for c in corners], [c.dot(up) for c in corners]
        start = FreeCAD.Vector(*camera.position.getValue().getValue())
        middle = start + ahead * camera.focalDistance.getValue()
        aim = right * ((max(across) + min(across)) / 2 - middle.dot(right)) + up * ((max(upward) + min(upward)) / 2 - middle.dot(up))
        width, height = view.getSize()
        first = camera.height.getValue()
        last = 1.2 * max(max(upward) - min(upward), (max(across) - min(across)) * height / float(width))
        begun, long = time.time(), 1.5 / SPEED
        while True:
            share = min((time.time() - begun) / long, 1.0)
            soft = share * share * (3.0 - 2.0 * share)
            where = start + aim * soft
            camera.position.setValue(where.x, where.y, where.z)
            camera.height.setValue(first + (last - first) * soft)
            QtWidgets.QApplication.processEvents()
            view.redraw()
            if share >= 1.0:
                break
            time.sleep(0.005)
    finally:
        view.setAnimationEnabled(True)


def zoomOn(shape, turn, seconds=4.0):
    """Show ``shape`` alone, seen along ``turn``, and come closer to it. It is a copy made for the view: hiding the panel of a wing would hide its
    ribs with it. Everything is put back afterwards."""
    state = {o.Name: o.ViewObject.Visibility for o in doc.Objects}
    piece = doc.addObject("Part::Feature", "APD_Zoom")
    try:
        piece.Shape = shape.copy()
        piece.ViewObject.ShapeColor = (0.85, 0.65, 0.35)
        for o in doc.Objects:
            if o != piece:
                o.ViewObject.Visibility = False
        view.setAnimationEnabled(False)
        view.setCameraOrientation(turn)
        QtWidgets.QApplication.processEvents()
        view.fitAll()
        camera = view.getCameraNode()
        near = camera.height.getValue()
        begun, long = time.time(), 1.8 / SPEED
        while True:
            share = min((time.time() - begun) / long, 1.0)
            camera.height.setValue(near * (2.6 - 1.6 * share * share * (3.0 - 2.0 * share)))
            QtWidgets.QApplication.processEvents()
            view.redraw()
            if share >= 1.0:
                break
            time.sleep(0.005)
        wait(seconds)
    finally:
        doc.removeObject(piece.Name)
        for _ in range(2):  # a parent shown again shows its children: the second pass hides those that were hidden
            for name, visible in state.items():
                doc.getObject(name).ViewObject.Visibility = visible
        view.setAnimationEnabled(True)


def resume(collector):
    """Click "Resume the sequence" of the guide, where the film shows it."""
    if collector.paused or collector.cursor is None:
        say("« Reprendre la séquence »", "“Resume the sequence”", 1.5)
        collector.guide.resumeButton.click()
        wait(0.8)


def validate(collector, french, english):
    if not collector.validate():
        problems.append("%s: not validated (%s)" % (english, collector.guide.notice.text()))
        collector._close()
        return
    note("Valider : " + french, "Validate: " + english)


try:
    WH.setShown(True)
    FH.setShown(True)
    WD.shutdown()
    look()
    say("AirPlaneDesign : de trois vues à un avion", "AirPlaneDesign: from three views to an aircraft", 4)

    # ---------------------------------------------------------------- the wizard, at half speed
    pace[0] = 2.2
    wizard = AWZ.makeWizard(doc, mw)
    wizard.quiet = True
    wizard.show()
    bottomLeft(wizard)
    wait(1)
    say("L'assistant : nom, envergure, profils", "The wizard: name, span, airfoils", 1)
    wizard.nameEdit.setText("Demo-1")
    note("Nom : Demo-1", "Name: Demo-1")
    wait(0.6)
    wizard.spanSpin.setValue(2000)
    note("Envergure : 2000 mm", "Span: 2000 mm")
    wait(0.6)
    for key, profile in (("wing", "NACA 2412"), ("stabiliser", "NACA 0009"), ("fin", "NACA 0009")):
        wizard.profileEdits[key].setText(profile)
        fr, en = {"wing": ("aile", "wing"), "stabiliser": ("stabilisateur", "stabiliser"), "fin": ("dérive", "fin")}[key]
        note("Profil %s : %s" % (fr, profile), "Airfoil of the %s: %s" % (en, profile))
        wait(0.6)
    wait(1.5)
    wizard.validateCurrentPage()
    wizard.next()
    wait(1)

    plane = wizard.plane()
    wizard.hide()
    say("Découper la planche trois vues", "Cut the three-view sheet", 1)
    dialog = SW.makeDialog(SHEET, mw)
    dialog.show()
    wait(2)
    dialog.suggest()
    note("Les rectangles des vues sont proposés", "The rectangles of the views are proposed")
    wait(1.5)
    proposals = dialog.proposed
    by_y = sorted(range(len(proposals)), key=lambda i: proposals[i][1])
    for role, fr, en, index in (("top", "dessus", "top", min(by_y[:2], key=lambda i: proposals[i][0])),
                                ("nose", "face", "nose-on", max(by_y[:2], key=lambda i: proposals[i][0])),
                                ("profile", "profil", "profile", by_y[-1])):
        dialog.useProposal(role, index + 1)
        note("Vue de %s choisie" % fr, "The %s view is chosen" % en)
        wait(0.8)
    dialog.checked.setChecked(True)
    wait(1.5)
    cuts = dialog.cuts()
    dialog.close()
    SC.addSheetPlans(doc, plane, SHEET, cuts)
    doc.recompute()
    wizard._mark("sheet")
    wizard.show()
    bottomLeft(wizard)
    plans = wizard.plans()
    for plan in plans.values():
        plan.ViewObject.Transparency = 55
    note("Les trois plans sont dans l'avion", "The three plans are in the aircraft")
    look("top")
    boxes = {"top": cuts["top"][0], "side": cuts["nose"][0], "front": cuts["profile"][0]}

    def P(view_name, x, y):
        return PS.worldOf(plans[view_name], (x - boxes[view_name][0], y - boxes[view_name][1]))

    say("Mettre les plans à l'échelle", "Scale the plans", 1)
    steps = AWZ.calibrationSteps(wizard)
    wizard._run(steps, lambda pts: AWZ.calibrationApply(wizard, steps, pts), "scale")
    wait(1)
    feed(wizard.collector, [P(*q) for q in (("top", 365, 70), ("top", 365, 590), ("side", 990, 315), ("side", 1510, 315), ("top", 60, 330), ("top", 700, 330), ("front", 60, 900), ("front", 700, 900))])
    validate(wizard.collector, "les plans sont à l'échelle", "the plans are scaled")
    wait(1.5)

    say("Les points principaux : nez, aile, stabilisateur, dérive", "The main points: nose, wing, stabiliser, fin", 1)
    anchors = AWZ.anchorSteps(wizard)
    wizard._run(anchors, lambda pts: AWZ.anchorApply(wizard, anchors, pts), "points")
    wait(1)
    feed(wizard.collector, [P("front", *q) for q in ((60, 900), (300, 905), (610, 880), (600, 872))])
    validate(wizard.collector, "points principaux", "main points")
    wait(1)

    say("La forme de l'aile, sur la vue de dessus", "The wing shape, on the top view", 1)
    ask, QtWidgets.QInputDialog.getInt = QtWidgets.QInputDialog.getInt, lambda *args: (1, True)
    try:
        wizard.runStep("wing")
    finally:
        QtWidgets.QInputDialog.getInt = ask
    wait(1)
    collector = wizard.collector
    feed(collector, [P("top", *q) for q in ((300, 330), (450, 330), (330, 70), (430, 70))], 0.8)
    say("Une pause : on ajuste les points sur le contour", "A pause: adjust the points on the outline", 3)
    collector.guide.tableButton.setChecked(True)
    collector.highlight(3)
    say("Le tableau des points : le point choisi est en vert", "The table of the points: the chosen one is green", 2.5)
    wrong = collector.coordinates()[3]
    right = plans["top"].Placement.inverse().multVec(P("top", 400, 70))
    for k in range(1, 7):
        collector.setCoordinates(3, wrong[0] + (right.x - wrong[0]) * k / 6.0, wrong[1] + (right.y - wrong[1]) * k / 6.0)
        collector.highlight(3)
        wait(0.3)
    note("Le bord de fuite du saumon est corrigé dans le tableau", "The tip trailing edge is corrected in the table")
    wait(1.5)
    collector.highlight(None)
    resume(collector)
    say("Puis le dièdre, sur la vue de face", "Then the dihedral, on the nose-on view", 1)
    feed(collector, [P("side", *q) for q in ((1250, 330), (990, 315))], 0.8)
    validate(collector, "forme de l'aile", "wing shape")
    wait(1.5)

    say("Stabilisateur et dérive", "Stabiliser and fin", 0.5)
    for key, surface, fr, en, points in (("tail", "stabiliser", "forme du stabilisateur", "stabiliser shape", [("top", 610, 330), ("top", 690, 330), ("top", 635, 220), ("top", 680, 220)]),
                                         ("fin", "fin", "forme de la dérive", "fin shape", [("front", 600, 872), ("front", 690, 872), ("front", 640, 772), ("front", 680, 772)])):
        tail = AWZ.planformSteps(wizard, surface, 1)
        wizard._run(tail, lambda pts, s=surface, t=tail: AWZ.planformApply(wizard, s, 1, t, pts), key)
        wait(0.5)
        feed(wizard.collector, [P(*q) for q in points])
        validate(wizard.collector, fr, en)
        wait(0.8)

    say("Le cône d'hélice : sa pointe et les deux bords de son arrière", "The spinner: its tip and the two edges of its back", 1.5)
    look("side")
    wizard.runStep("spinner")
    wait(1)
    feed(wizard.collector, [P("front", 60, 900), P("front", 100, 900 - body_half(100)), P("front", 100, 900 + body_half(100))], 1.0)
    validate(wizard.collector, "longueur et diamètre du cône", "length and diameter of the spinner")
    wait(1.5)

    say("Le contour du fuselage : profil, axe et côté", "The fuselage outlines: profile, axis and side", 1.5)
    xs = (100, 160, 250, 380, 560, 698)
    wizard.outlinePoints.setValue(len(xs))
    wizard.runStep("fuselage")
    wait(1)
    outline = [P("front", x, 900 - body_half(x)) for x in xs] + [P("front", x, 900 + body_half(x)) for x in xs]
    outline += [P("top", 100, 330), P("top", 698, 330)] + [P("top", x, 330 - body_half(x)) for x in xs]
    feed(wizard.collector, outline, 0.25)
    validate(wizard.collector, "contour du fuselage", "fuselage outlines")
    wait(1.5)

    pace[0] = 1.6
    wizard.show()
    wizard.next()
    bottomLeft(wizard)
    say("La génération : un résumé", "The generation: a summary", 3)
    wizard.build()
    doc.recompute()
    wizard.close()
    for plan in plans.values():
        plan.ViewObject.Visibility = False
    pace[0] = 1.0
    note("L'avion est généré, les plans sont masqués", "The aircraft is generated, the plans are hidden")
    look()
    say("Afficher les deux moitiés de l'aile et du stabilisateur", "Show both halves of the wing and of the stabiliser", 1.5)
    for wing in plane.Wings:
        if str(getattr(wing, "Role", "wing")) != "fin":
            done(A.set_wing_symmetry(wing.Name, True, show_mirror=True, document=doc.Name), "Image miroir affichée", "Mirror image shown")
    look()
    say("L'avion : aile, empennage, fuselage et cône", "The aircraft: wing, tail, fuselage and spinner", 2)
    orbit(360, 9.0)

    body = next(o for o in doc.Objects if "StationX" in o.PropertiesList)

    # ---------------------------------------------------------------- the wing
    def editWing():
        wing = next(w for w in plane.Wings if str(getattr(w, "Role", "wing")) == "wing")
        look("top")
        dock = WD.showDock()
        FreeCADGui.Selection.clearSelection()
        dock.followSelection([wing])
        look("top")
        say("Modifier l'aile : le panneau et les poignées 3D", "Editing the wing: the panel and the 3D handles", 3)
        listed = done(A.list_panels(wing.Name, document=doc.Name), "Liste des tronçons de l'aile", "Panels of the wing listed")
        panel = listed["panels"][0]["name"]
        shape = PE.geometryOf(wing, doc.getObject(panel))
        for field, fr, en, changes in (("span", "L'envergure du tronçon", "The span of the panel", (50, 100, 150)),
                                       ("tip_chord", "La corde au saumon", "The tip chord", (15, 30, 45))):
            if field not in shape:
                continue
            say(fr, en, 0.5)
            for more in changes:
                value = shape[field] + more
                done(A.set_panel(wing.Name, panel, {field: value}, document=doc.Name), "%s : %.0f mm" % (fr, value), "%s: %.0f mm" % (en, value))
                wait(0.8)
        wait(1.5)

        def tab(page, french, english):
            """Show a tab of the wing panel; on the ribs one, a rib of the middle so that its drawing is seen."""
            dock.tabs.setCurrentWidget(getattr(dock, page))
            note("Onglet « %s »" % french, "“%s” tab" % english)
            wait(0.6)
            if page == "ribsTab" and dock.ribList.count():
                dock.ribList.setCurrentRow(dock.ribList.count() // 2)
                wait(1.2)

        def add(french, english, call):
            say(french, english, 1.0)
            answer = done(call(), french, english)
            doc.recompute()
            wait(2.0)
            return answer.get("element")

        def change(element, values, french, english):
            done(A.set_structure(wing.Name, element, values, document=doc.Name), french, english)
            doc.recompute()
            wait(1.5)

        lookAtWing(wing)
        tab("ribsTab", "Nervures", "Ribs")
        say("Les nervures : dix par tronçon, en 3 mm", "The ribs: ten in the panel, 3 mm thick", 1.0)
        done(A.set_panel(wing.Name, panel, {"ribs": 10}, document=doc.Name), "Dix nervures", "Ten ribs")
        wait(1.0)
        done(A.set_panel_rib_thickness(panel, 3.0, document=doc.Name), "Épaisseur des nervures : 3 mm", "Rib thickness: 3 mm")
        wait(2.0)
        tab("ribsTab", "Nervures", "Ribs")
        tab("structureTab", "Structure", "Structure")
        add("La clé d'aile", "The wing key", lambda: A.add_key(wing.Name, document=doc.Name))
        comb = add("Le peigne", "The comb", lambda: A.add_comb(wing.Name, {"chord": 20.0}, document=doc.Name))
        change(comb, {"Orientation": "chord", "ChordPosition": 20.0}, "Le peigne suit l'effilement, à 20 % de la corde", "The comb follows the taper, at 20 % of the chord")
        add("Alléger les nervures", "Lighten the ribs", lambda: A.add_lightening(wing.Name, document=doc.Name))
        tab("ribsTab", "Nervures", "Ribs")
        wait(1.5)
        ribs = A.list_panels(wing.Name, document=doc.Name)["panels"][0]["ribs"]
        say("Zoom sur une nervure allégée", "A close look at a lightened rib", 0.3)
        zoomOn(doc.getObject(ribs[len(ribs) // 2]["name"]).Shape, FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 90))
        lookAtWing(wing)
        tab("structureTab", "Structure", "Structure")
        say("Alléger le peigne", "Lighten the comb", 1.0)
        change(comb, {"HoleShape": "profile"}, "Trous dans le peigne", "Holes in the comb")
        web = doc.getObject("WingCombBody").Shape
        box = web.BoundBox
        part = web.common(Part.makeBox(box.XLength + 20, 320, box.ZLength + 20, FreeCAD.Vector(box.XMin - 10, box.YMin + 250, box.ZMin - 10)))
        say("Zoom sur le peigne allégé", "A close look at the lightened comb", 0.3)
        zoomOn(part, FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), -90).multiply(FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 90)))
        lookAtWing(wing)
        add("Les ailerons", "The ailerons", lambda: A.add_control_surface(wing.Name, "aileron", document=doc.Name))
        wait(1.5)
        WD.shutdown()

    step("wing", editWing)

    def controls():
        FreeCADGui.Selection.clearSelection()
        look()
        for surface in plane.Wings:
            role = str(getattr(surface, "Role", "wing"))
            if role == "wing":
                continue
            kind, french, english = {"stabiliser": ("elevator", "La gouverne de profondeur, sur le stabilisateur", "The elevator, on the stabiliser"),
                                     "fin": ("rudder", "La gouverne de direction, sur la dérive", "The rudder, on the fin")}[role]
            say(french, english, 1.0)
            done(A.add_control_surface(surface.Name, kind, document=doc.Name), french, english)
            doc.recompute()
            wait(2.5)

    step("control surfaces", controls)

    # ---------------------------------------------------------------- the fuselage
    def editFuselage():
        FreeCADGui.Selection.clearSelection()
        look("side")
        panel = FD.show(body)
        wait(0.5)
        look("side")
        panel.tabs.setCurrentIndex(FD.TABS.index("segment"))
        say("Modifier le fuselage : la hauteur d'une section", "Editing the fuselage: the height of a section", 2)
        stations = FO.stationsOf(body)
        index = max(range(1, len(stations) - 1), key=lambda i: stations[i]["height"])
        panel.list.setCurrentRow(index)
        for _ in range(3):
            stations = FO.stationsOf(body)
            stations[index]["height"] += 12.0
            FO.setStations(body, stations)
            note("Section %d : hauteur %.0f mm" % (index + 1, stations[index]["height"]), "Section %d: height %.0f mm" % (index + 1, stations[index]["height"]))
            panel.later()
            wait(0.8)
        wait(1.5)

    step("fuselage", editFuselage)

    def formers():
        panel = FD.show(body)
        if not FS.formersOf(body):
            panel.createStructure()
            note("Création des couples et des lisses", "Formers and stringers created")
        panel.tabs.setCurrentIndex(FD.TABS.index("formers"))
        say("Couples et lisses", "Formers and stringers", 3)
        stations = FO.stationsOf(body)
        free = [i for i in range(1, len(stations) - 1) if not FS.insideSegment(body, i)]
        segment = max(free or range(1, len(stations) - 1), key=lambda i: stations[i + 1]["x"] - stations[i]["x"])
        panel.list.setCurrentRow(segment)
        wait(0.5)
        say("« Créer un couple » dans le tronçon choisi", "“Make a former” in the chosen segment", 1.5)
        if free:
            panel.segmentFormerButton.click()
            note("Un couple est créé dans le tronçon %d" % (segment + 1), "A former is made in segment %d" % (segment + 1))
        wait(1.5)
        former = doc.getObject(panel.currentFormer) if panel.currentFormer else None
        if former is None:
            return
        say("Ses poignées vertes le font glisser", "Its green handles slide it", 1.5)
        for dx in (10, 10, 10, -10, -10):
            FS.setFormer(former, x=float(former.X) + dx)
            note("Le couple est à %.0f mm du nez" % float(former.X), "The former is %.0f mm from the nose" % float(former.X))
            panel.later()
            wait(0.7)
        wait(1)

    step("formers", formers)

    def hatch():
        panel = FD.show(body)
        panel.tabs.setCurrentIndex(FD.TABS.index("structure"))
        look()
        found = sorted(FS.formersOf(body), key=lambda o: o.X)
        say("Une trappe (bêta)", "A hatch (beta)", 1.5)
        done(A.set_fuselage_hatch(body.Name, float(found[2].X) - 1.0, float(found[-1].X) - 30.0, depth=25.0, document=doc.Name), "Trappe ajoutée", "Hatch added")
        panel.later()
        wait(3)

    step("hatch", hatch)

    def canopy():
        panel = FD.show(body)
        look("side")
        shape = FO.stationsOf(body)
        length = shape[-1]["x"]

        def top(x):
            a, b = next((a, b) for a, b in zip(shape, shape[1:]) if x <= b["x"])
            return a["z"] + a["height"] / 2 + (b["z"] + b["height"] / 2 - a["z"] - a["height"] / 2) * (x - a["x"]) / (b["x"] - a["x"])

        line = [[length * share, top(length * share) + above] for share, above in ((0.22, 3), (0.27, 75), (0.36, 95), (0.48, 4))]
        say("Une verrière (bêta)", "A canopy (beta)", 1.5)
        done(A.set_fuselage_canopy(body.Name, line, 170.0, document=doc.Name), "Verrière ajoutée", "Canopy added")
        panel.later()
        wait(3)

    step("canopy", canopy)

    FreeCADGui.Selection.clearSelection()
    handles(False)
    view.setAnimationEnabled(False)
    view.setCameraOrientation(FreeCAD.Rotation(*FINAL_VIEW))
    view.fitAll()
    view.setAnimationEnabled(True)
    say("AirPlaneDesign 0.8.7 pour FreeCAD", "AirPlaneDesign 0.8.7 for FreeCAD", 1)
    orbit(360, 12.0, last=True)
    wait(2)
finally:
    if wizard is not None:  # a story that stopped half way must leave no panel behind
        collector = getattr(wizard, "collector", None)
        if collector is not None and not collector.closed:
            collector._close()
        wizard.close()
    banner.hide()
    banner.deleteLater()
    WH.setShown(balls[0])
    FH.setShown(balls[1])
    QtCore.QCoreApplication.removeTranslator(translator)
    writeCommentary()
    print("commentary:", OUT, flush=True)
    print("VIDEO DEMO DONE — %s" % ("ALL OK" if not problems else "PROBLEMS: %s" % problems), flush=True)
