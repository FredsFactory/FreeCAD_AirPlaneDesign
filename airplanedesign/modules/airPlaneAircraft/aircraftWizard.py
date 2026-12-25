"""The aircraft wizard (roadmap 0.8.4): *Air Plane Design > Aircraft wizard...*

Three pages:

1. **The aircraft**: name, description, target span, the profile of the wing, of the stabiliser and of the fin (a NACA code or a .dat file; plank profiles come later),
   the tail (conventional: stabiliser and fin; V tail: one surface turned by the angle of the V).
2. **The three views** (optional: without them the proportions of the span are used): cut the sheet, calibrate the plans on the span, click the main points on the
   profile (the nose, the leading edge of the root of the wing, of the stabiliser or V tail, of the fin) and, if you want the exact shape, read the planform of each
   surface. The aircraft is made when the first plan is added, because the plans live in its tree; cancelling the wizard removes it.
3. **The generation**: what will be made, then the wing, the tail and their frames, as one undo step.

The picks run as a sequence of ``PlanPicker`` (``PickSequence``): a generator says which plan to click, how many points and what to tell the user, and receives the
points; the wizard hides itself while the 3D view is clicked.
"""

__title__ = "AirPlaneDesign - aircraft wizard"

import math

import FreeCAD

from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate

try:
    import FreeCADGui
except ImportError:  # pragma: no cover - no interface
    FreeCADGui = None

from airplanedesign.modules.airPlanePlans import planImages as PI
from airplanedesign.modules.airPlanePlans import planScale as PS
from . import aircraftSpec as AS
from . import wizardHelp as WH


class PickSequence:
    """Runs a generator of picks: it yields ``(plan, count, text)`` and receives the list of world points clicked on that plan. ``finished()`` when the generator
    ends, ``cancelled()`` on Escape. ``feed(points)`` answers the current pick without the mouse (the tests)."""

    def __init__(self, view, generator, prompt, finished, cancelled, title="", outline=None, explanation=""):
        from airplanedesign.modules.airPlanePlans.pickGuide import PickGuide

        self.view, self.generator, self.prompt, self.finished, self.cancelled = view, generator, prompt, finished, cancelled
        self.picker = None
        self.index = 0  # the points entered so far, in the whole sequence
        self.guide = None
        if outline:  # the panel that stays on the screen: which point is being entered, the list of all of them, a few words on how
            self.guide = PickGuide(FreeCADGui.getMainWindow() if FreeCADGui is not None else None, title, outline, explanation, cancel=self._guideCancel)
        self._advance(None)

    def _closeGuide(self):
        if self.guide is not None:
            self.guide.close()
            self.guide = None

    def _guideCancel(self):
        if self.picker is not None:
            self.picker.cancel()
        else:
            self._cancel()

    def _clicked(self, _index, _point):
        self.index += 1
        if self.guide is not None:
            self.guide.setCurrent(self.index)

    def _advance(self, points):
        from airplanedesign.modules.airPlanePlans.planCommand import VIEW_COMMANDS
        from airplanedesign.modules.airPlanePlans.planPicker import PlanPicker

        try:
            plan, count, text = next(self.generator) if points is None else self.generator.send(points)
        except StopIteration:
            self.prompt("")
            self._closeGuide()
            self.finished()
            return
        except Exception as exc:  # noqa: BLE001 - a step that cannot be done (a refused value): say it, stop, give the wizard back
            FreeCAD.Console.PrintError("%s\n" % exc)
            self.prompt("")
            self._closeGuide()
            self.cancelled()
            return
        try:
            getattr(self.view, VIEW_COMMANDS[plan.PlanView])()  # look at the plan straight on
            self.view.fitAll()
        except Exception:  # noqa: BLE001 - a view without these commands (tests)
            pass
        self.prompt(text)
        self.picker = PlanPicker(self.view, plan, count, self._advance, self._cancel, onPoint=self._clicked)

    def _cancel(self):
        self.prompt("")
        self._closeGuide()
        self.cancelled()

    def feed(self, points):
        picker, self.picker = self.picker, None
        picker.close()
        self.index += len(points)
        if self.guide is not None:
            self.guide.setCurrent(self.index)
        self._advance(points)


def calibrationFlow(wizard):
    """Pick flow: the two wing tips on the top plan (and on the nose-on plan), then the nose and the tail on the top plan and on the profile."""
    from airplanedesign.modules.airPlanePlans import planCommand as PC

    plans = wizard.plans()
    span = wizard.spec["span"]
    if "top" in plans:
        tips = yield (plans["top"], 2, translate("AircraftWizard", "Top plan: click the two wing tips (the span is %g mm) - Escape cancels") % span)
        PC.calibrate(wizard.doc, plans["top"], tips[0], tips[1], span)
    if "side" in plans:
        tips = yield (plans["side"], 2, translate("AircraftWizard", "Nose-on plan: click the two wing tips (%g mm) - Escape cancels") % span)
        PC.calibrate(wizard.doc, plans["side"], tips[0], tips[1], span)
    if "top" in plans and "front" in plans:
        ends = yield (plans["top"], 2, translate("AircraftWizard", "Top plan: click the nose, then the end of the tail (the profile is scaled on that length)"))
        length = PS.measure(ends[0], ends[1])
        ends = yield (plans["front"], 2, translate("AircraftWizard", "Profile: click the same two points, the nose then the end of the tail"))
        PC.calibrate(wizard.doc, plans["front"], ends[0], ends[1], length)


def calibrationOutline(wizard):
    """The points of ``calibrationFlow``, one text per click, in order."""
    plans = wizard.plans()
    out = []
    if "top" in plans:
        out += [translate("AircraftWizard", "Top plan: the first wing tip"), translate("AircraftWizard", "Top plan: the other wing tip")]
    if "side" in plans:
        out += [translate("AircraftWizard", "Nose-on plan: the first wing tip"), translate("AircraftWizard", "Nose-on plan: the other wing tip")]
    if "top" in plans and "front" in plans:
        out += [translate("AircraftWizard", "Top plan: the nose"), translate("AircraftWizard", "Top plan: the end of the tail"),
                translate("AircraftWizard", "Profile: the nose"), translate("AircraftWizard", "Profile: the end of the tail")]
    return out


def _anchorNames(wizard):
    names = [("nose", translate("AircraftWizard", "the nose")), ("wing", translate("AircraftWizard", "the leading edge of the root of the wing"))]
    if wizard.spec["tail"] == "v":
        names.append(("vtail", translate("AircraftWizard", "the leading edge of the root of the V tail")))
    else:
        names += [("stabiliser", translate("AircraftWizard", "the leading edge of the root of the stabiliser")), ("fin", translate("AircraftWizard", "the leading edge of the root of the fin"))]
    return names


def anchorOutline(wizard):
    """The points of ``anchorFlow``, one text per click."""
    return [translate("AircraftWizard", "Profile: click %s") % text for _key, text in _anchorNames(wizard)]


def planformOutline(wizard, surface, panels):
    """The points of ``planformFlow``, one text per click."""
    from airplanedesign.modules.airPlanePlans import planTrace as PT

    plans = wizard.plans()
    role = {"wing": "wing", "stabiliser": "stabiliser", "vtail": "stabiliser", "fin": "fin"}[surface]
    main, side, _axis = PT.surfacePlans(plans, role)
    where = translate("AircraftWizard", "Profile") if main.PlanView == "front" else translate("AircraftWizard", "Top plan")
    out = ["%s: %s" % (where, label) for label in PT.stationLabels(panels)]
    if side is not None and surface == "wing":
        out += [translate("AircraftWizard", "Nose-on plan: the wing at station %d of %d") % (i + 1, panels + 1) for i in range(panels + 1)]
    return out


def anchorFlow(wizard):
    """Pick flow: the nose and the leading edge of the root of each surface, on the profile (x and z; the roots are on the axis)."""
    plans = wizard.plans()
    names = _anchorNames(wizard)
    for key, text in names:
        point = yield (plans["front"], 1, translate("AircraftWizard", "Profile: click %s - Escape cancels") % text)
        wizard.spec["points"][key] = (point[0].x, point[0].z)


def planformFlow(wizard, surface, panels):
    """Pick flow: the planform of ``surface`` (leading and trailing edge of each station) on the top plan, or on the profile for a fin; a wing also reads its dihedral
    on the nose-on plan."""
    from airplanedesign.modules.airPlanePlans import planTrace as PT

    plans = wizard.plans()
    role = {"wing": "wing", "stabiliser": "stabiliser", "vtail": "stabiliser", "fin": "fin"}[surface]
    main, side, axis = PT.surfacePlans(plans, role)
    labels = PT.stationLabels(panels)
    points = []
    for i, label in enumerate(labels):
        got = yield (main, 1, translate("AircraftWizard", "%s: click %s (%d of %d)") % (translate("AircraftSpec", AS.LABELS[surface]), label, i + 1, len(labels)))
        points.append(got[0])
    side_points = None
    if side is not None and surface == "wing":
        side_points = []
        for i in range(panels + 1):
            got = yield (side, 1, translate("AircraftWizard", "Nose-on plan: click the wing at station %d of %d (the root is 1)") % (i + 1, panels + 1))
            side_points.append(got[0])
    rows, report = PT.planformRows(points, side_points, axis=axis)
    wizard.spec.setdefault("origins", {})[surface] = tuple(report["origin"])  # the clicked root leading edge on the plan this surface was read on
    if surface == "wing":  # where the root leading edge is on the top plan and a point of the root on the nose-on plan: the plans are aligned on them at the end
        wizard.spec["alignment"] = {"top": tuple(report["origin"])}
        if side_points:
            wizard.spec["alignment"]["side"] = tuple(side_points[0])
    if surface == "vtail":  # the top view shows the projection of the halves: their length is longer by the angle of the V
        for row in rows:
            row["span"] /= math.cos(math.radians(float(wizard.spec["vangle"])))
    wizard.spec["planforms"][surface] = rows


def makeWizard(doc, parent=None, plane=None):
    """The wizard (a ``QWizard``) for the document ``doc``. ``plane``: an aircraft the wizard made before (its spec is kept in it): the wizard reopens on it, with what it
    was given, and *Regenerate* replaces its surfaces (its plans stay). ``AS.SpecError`` when the aircraft has no spec."""
    from PySide import QtCore, QtWidgets

    class Wizard(QtWidgets.QWizard):
        def __init__(self):
            super().__init__(parent)
            self.setWindowTitle(translate("AircraftWizard", "Aircraft wizard"))
            self.resize(760, 620)
            self.doc = doc
            self._done = set()  # the steps of page 2 that are done
            self.messages = []  # what the wizard told the user (a test can read it; the box is shown unless ``quiet``)
            self.quiet = False
            self.spec = AS.newSpec()
            self._plane = None
            self._created = False  # the wizard made the aircraft (Cancel removes it); False for one it was reopened on
            self.sequence = None
            self.addPage(self._describePage())
            self.addPage(self._plansPage())
            self.addPage(self._generatePage())
            self.guides = []  # the open help windows
            self.setOption(QtWidgets.QWizard.HaveHelpButton, True)
            self.helpRequested.connect(self.showHelp)
            self.currentIdChanged.connect(self._pageChanged)
            self.rejected.connect(self.discard)
            self.setButtonText(QtWidgets.QWizard.FinishButton, translate("AircraftWizard", "Generate the aircraft"))
            if plane is not None:
                self.load(plane)

        def warn(self, text):
            """Tell the user something is wrong (a message box; nothing is shown when ``quiet``, for the tests)."""
            self.messages.append(text)
            if not self.quiet:
                QtWidgets.QMessageBox.warning(self, self.windowTitle(), text)

        def confirm(self, text):
            """Ask the user to confirm (a Yes / No box; always yes when ``quiet``, for the tests)."""
            self.messages.append(text)
            if self.quiet:
                return True
            return QtWidgets.QMessageBox.question(self, self.windowTitle(), text) == QtWidgets.QMessageBox.Yes

        def load(self, plane):
            """Reopen on ``plane``: the fields, the points and shapes already read, the steps that are done."""
            spec = AS.loadSpec(plane)
            if spec is None:
                raise AS.SpecError(translate("AircraftWizard", "%s was not made by the aircraft wizard: there is nothing to reopen") % plane.Label)
            self.spec, self._plane, self._created = spec, plane, False
            self.setWindowTitle("%s - %s" % (translate("AircraftWizard", "Aircraft wizard"), plane.Label))
            self.setButtonText(QtWidgets.QWizard.FinishButton, translate("AircraftWizard", "Regenerate the aircraft"))
            self.nameEdit.setText(spec["name"])
            self.descriptionEdit.setPlainText(spec.get("description", ""))
            self.spanSpin.setValue(float(spec["span"]))
            for surface in ("wing", "stabiliser", "fin"):
                self.profileEdits[surface].setText(spec["profiles"].get(surface, AS.DEFAULT_PROFILES[surface]))
            if spec["tail"] == "v":
                self.profileEdits["stabiliser"].setText(spec["profiles"].get("vtail", AS.DEFAULT_PROFILES["vtail"]))
            self.vangle.setValue(float(spec.get("vangle", AS.DEFAULT_V_ANGLE)))
            (self.vtail if spec["tail"] == "v" else self.conventional).setChecked(True)
            from airplanedesign.modules.airPlanePlans import sheetCut as SC

            plans = PI.plans(self.doc, plane)
            done = {"sheet": SC.sheetOf(plane) is not None, "scale": bool(plans) and all(p.Calibrated for p in plans.values()), "points": bool(spec["points"]),
                    "wing": "wing" in spec["planforms"], "tail": bool({"stabiliser", "vtail"} & set(spec["planforms"])), "fin": "fin" in spec["planforms"]}
            for key, value in done.items():
                self._mark(key, value)

        def inform(self, text):
            self.messages.append(text)
            if not self.quiet:
                QtWidgets.QMessageBox.information(self, self.windowTitle(), text)

        # ------------------------------------------------------------------ page 1
        def _describePage(self):
            page = QtWidgets.QWizardPage()
            page.setTitle(translate("AircraftWizard", "1. The aircraft"))
            form = QtWidgets.QFormLayout(page)
            self.nameEdit = QtWidgets.QLineEdit(self.spec["name"])
            self.descriptionEdit = QtWidgets.QPlainTextEdit()
            self.descriptionEdit.setFixedHeight(60)
            self.spanSpin = QtWidgets.QDoubleSpinBox()
            self.spanSpin.setRange(*AS.SPAN_LIMITS)
            self.spanSpin.setDecimals(0)
            self.spanSpin.setSuffix(" mm")
            self.spanSpin.setValue(self.spec["span"])
            self.spanSpin.setToolTip(translate("AircraftWizard", "The span of the wing, tip to tip: the plans are scaled on it"))
            form.addRow(translate("AircraftWizard", "Name"), self.nameEdit)
            form.addRow(translate("AircraftWizard", "Description"), self.descriptionEdit)
            form.addRow(translate("AircraftWizard", "Target span"), self.spanSpin)
            self.profileEdits = {}
            for surface in ("wing", "stabiliser", "fin"):
                edit = QtWidgets.QLineEdit(AS.DEFAULT_PROFILES[surface])
                edit.setToolTip(translate("AircraftWizard", "A NACA code (NACA 2412) or the path of a .dat file"))
                self.profileEdits[surface] = edit
            self.stabLabel = QtWidgets.QLabel()
            form.addRow(translate("AircraftWizard", "Profile of the wing"), self.profileEdits["wing"])
            form.addRow(self.stabLabel, self.profileEdits["stabiliser"])
            self.finLabel = QtWidgets.QLabel(translate("AircraftWizard", "Profile of the fin"))
            form.addRow(self.finLabel, self.profileEdits["fin"])
            self.plank = QtWidgets.QComboBox()
            self.plank.addItem(translate("AircraftWizard", "Airfoil profiles"))
            self.plank.addItem(translate("AircraftWizard", "Plank (flat plate) profiles - coming later"))
            self.plank.model().item(1).setEnabled(False)
            form.addRow(translate("AircraftWizard", "Kind of profile"), self.plank)
            self.conventional = QtWidgets.QRadioButton(translate("AircraftWizard", "Conventional: stabiliser and fin"))
            self.vtail = QtWidgets.QRadioButton(translate("AircraftWizard", "V tail"))
            self.conventional.setChecked(True)
            self.vangle = QtWidgets.QDoubleSpinBox()
            self.vangle.setRange(*AS.V_LIMITS)
            self.vangle.setValue(AS.DEFAULT_V_ANGLE)
            self.vangle.setSuffix("°")
            self.vangle.setToolTip(translate("AircraftWizard", "The angle of each half of the V above the horizontal"))
            row = QtWidgets.QHBoxLayout()
            row.addWidget(self.vtail)
            row.addWidget(QtWidgets.QLabel(translate("AircraftWizard", "angle of the V")))
            row.addWidget(self.vangle)
            form.addRow(translate("AircraftWizard", "Tail"), self.conventional)
            form.addRow("", row)
            self.vtail.toggled.connect(self._tailChanged)
            self._tailChanged()
            return page

        def _tailChanged(self):
            v = self.vtail.isChecked()
            self.stabLabel.setText(translate("AircraftWizard", "Profile of the V tail") if v else translate("AircraftWizard", "Profile of the stabiliser"))
            self.finLabel.setVisible(not v)
            self.profileEdits["fin"].setVisible(not v)
            self.vangle.setEnabled(v)
            self._updateHint()

        def _readPage1(self):
            """Put what page 1 holds in the spec."""
            s = self.spec
            s["name"] = self.nameEdit.text()
            s["description"] = self.descriptionEdit.toPlainText()
            s["span"] = self.spanSpin.value()
            s["tail"] = "v" if self.vtail.isChecked() else "conventional"
            s["vangle"] = self.vangle.value()
            s["profiles"] = {"wing": self.profileEdits["wing"].text(), "stabiliser": self.profileEdits["stabiliser"].text(), "fin": self.profileEdits["fin"].text(),
                             "vtail": self.profileEdits["stabiliser"].text()}

        # ------------------------------------------------------------------ page 2
        def _plansPage(self):
            page = QtWidgets.QWizardPage()
            page.setTitle(translate("AircraftWizard", "2. The three views (optional)"))
            layout = QtWidgets.QVBoxLayout(page)
            note = QtWidgets.QLabel(translate("AircraftWizard", "With the three views the aircraft takes their shape; without them it takes the proportions of the span (you can refine every surface afterwards). Do the steps in order; each can be done again."))
            note.setWordWrap(True)
            layout.addWidget(note)
            self.nextHintLabel = QtWidgets.QLabel()
            self.nextHintLabel.setWordWrap(True)
            self.nextHintLabel.setStyleSheet("font-weight: bold;")
            layout.addWidget(self.nextHintLabel)
            self.steps = {}
            for key, text, tip in (
                ("sheet", translate("AircraftWizard", "a. Cut the three-view sheet..."), translate("AircraftWizard", "Choose the image of the drawing and draw a rectangle around each view")),
                ("scale", translate("AircraftWizard", "b. Scale the plans..."), translate("AircraftWizard", "Click the two wing tips (the target span), then the nose and the tail of the fuselage")),
                ("points", translate("AircraftWizard", "c. Main points on the profile..."), translate("AircraftWizard", "Click the nose and the leading edge of the root of each surface")),
                ("wing", translate("AircraftWizard", "d. Shape of the wing..."), translate("AircraftWizard", "Click the leading and the trailing edge of each station")),
                ("tail", translate("AircraftWizard", "e. Shape of the stabiliser or V tail..."), translate("AircraftWizard", "Optional")),
                ("fin", translate("AircraftWizard", "f. Shape of the fin..."), translate("AircraftWizard", "Optional")),
            ):
                row = QtWidgets.QHBoxLayout()
                button = QtWidgets.QPushButton(text)
                button.setToolTip(tip)
                status = QtWidgets.QLabel(translate("AircraftWizard", "not done"))
                row.addWidget(button, 2)
                row.addWidget(status, 1)
                layout.addLayout(row)
                self.steps[key] = (button, status)
                button.clicked.connect(lambda _c=False, k=key: self.runStep(k))
            layout.addStretch(1)
            self._updateHint()
            return page

        def plane(self):
            """The aircraft that holds the plans: made when first needed (``discard`` removes it if the wizard is cancelled)."""
            if self._plane is None:
                from airplanedesign.modules.airPlanePlane import planeCommand as PLC

                self._readPage1()
                self._plane = PLC.createPlane(self.doc)
                self._created = True
                self._plane.Label = self.spec["name"].strip() or translate("AircraftWizard", "Aircraft")
            return self._plane

        def plans(self):
            return PI.plans(self.doc, self._plane) if self._plane is not None else {}

        def _mark(self, key, done=True):
            self.steps[key][1].setText(translate("AircraftWizard", "done") if done else translate("AircraftWizard", "not done"))
            (self._done.add if done else self._done.discard)(key)
            self._updateHint()

        def _tail(self):
            return "v" if self.vtail.isChecked() else "conventional"

        def nextStep(self):
            """The step of page 2 to do next (``plan`` of the guide), or None when all are done."""
            return WH.nextStep(self._done, self._tail())

        def _updateHint(self):
            """The sentence under the buttons of page 2: what to do now."""
            if hasattr(self, "nextHintLabel"):
                self.nextHintLabel.setText(WH.nextHint(self._done, self._tail()))

        def guide(self, page=None):
            """The help text of ``page`` (the current one by default), as HTML."""
            page = max(self.currentId(), 0) if page is None else page
            return WH.aircraftGuide(page, self._tail())

        def showHelp(self):
            """The Help button: a window with what to do on this page (it does not block the wizard)."""
            return WH.showGuide(self, translate("AircraftWizard", "Help - Aircraft wizard"), self.guide(), self.guides)

        def runStep(self, key):
            """The step ``key`` of page 2 (a button): returns True when it could start."""
            self._readPage1()
            try:
                if key == "sheet":
                    return self._cutSheet()
                need = {"scale": ("top",), "points": ("front",), "wing": (), "tail": (), "fin": ()}[key]
                self.plane()
                plans = self.plans()
                surface = {"wing": "wing", "tail": "vtail" if self.spec["tail"] == "v" else "stabiliser", "fin": "fin"}.get(key)
                if surface == "fin" and self.spec["tail"] == "v":
                    self.inform(translate("AircraftWizard", "A V tail has no fin."))
                    return False
                lacking = [v for v in need if v not in plans]
                if surface:
                    try:
                        from airplanedesign.modules.airPlanePlans import planTrace as PT

                        PT.surfacePlans(plans, {"wing": "wing", "stabiliser": "stabiliser", "vtail": "stabiliser", "fin": "fin"}[surface])
                    except PI.PlanError as exc:
                        lacking = [str(exc)]
                if lacking or not plans:
                    self.inform(translate("AircraftWizard", "The plan this step needs is not there: cut the three-view sheet first (step a)."))
                    return False
                if surface:
                    panels, ok = QtWidgets.QInputDialog.getInt(self, self.windowTitle(), translate("AircraftWizard", "Number of panels to read:"), 2 if surface == "wing" else 1, 1, 20)
                    if not ok:
                        return False
                    return self._run(planformFlow(self, surface, panels), key, planformOutline(self, surface, panels))
                if key == "scale":
                    return self._run(calibrationFlow(self), key, calibrationOutline(self))
                return self._run(anchorFlow(self), key, anchorOutline(self))
            except PI.PlanError as exc:
                self.warn(str(exc))
                return False

        def _cutSheet(self):
            from airplanedesign.modules.airPlanePlans import sheetCut as SC
            from airplanedesign.modules.airPlanePlans import sheetWizard as SW

            path, _filter = QtWidgets.QFileDialog.getOpenFileName(self, translate("AircraftWizard", "Image of the three-view sheet"), "", translate("AircraftWizard", "Images (*.png *.jpg *.jpeg *.bmp)"))
            if not path:
                return False
            plane = self.plane()
            self.hide()
            try:
                dialog = SW.makeDialog(path, self.parent(), initial=SC.cutsOf(SC.sheetOf(plane)) if SC.sheetOf(plane) is not None else None)
                if dialog.exec():
                    SC.addSheetPlans(self.doc, plane, path, dialog.cuts())
                    self.doc.recompute()
                    self._mark("sheet")
            finally:
                self.show()
            return True

        def _run(self, generator, key, outline=None):
            main = FreeCADGui.getMainWindow()

            def prompt(text):
                main.statusBar().showMessage(text) if text else main.statusBar().clearMessage()

            def back():
                prompt("")
                self.show()
                self.raise_()

            def finished():
                self._mark(key)
                back()

            self.hide()
            title = self.steps[key][0].text().rstrip(".")
            self.sequence = PickSequence(FreeCADGui.ActiveDocument.ActiveView, generator, prompt, finished, back, title=title, outline=outline,
                                         explanation=WH.stepExplanation({"tail": "tail"}.get(key, key)))
            return True

        # ------------------------------------------------------------------ page 3
        def _generatePage(self):
            page = QtWidgets.QWizardPage()
            page.setTitle(translate("AircraftWizard", "3. The generation"))
            layout = QtWidgets.QVBoxLayout(page)
            self.summary = QtWidgets.QTextBrowser()
            layout.addWidget(self.summary)
            return page

        def describe(self):
            """What will be made, as text: each surface, its size and where its shape comes from."""
            s = self.spec
            lines = ["<b>%s</b> - %s" % (s["name"], translate("AircraftWizard", "span %g mm") % s["span"])]
            points = AS.pointsOf(s)
            for surface in AS.surfacesOf(s):
                rows = AS.rowsOf(s, surface)
                source = translate("AircraftWizard", "read on the plans") if s["planforms"].get(surface) else translate("AircraftWizard", "proportions of the span")
                at = "" if surface == "wing" else translate("AircraftWizard", ", root at x=%.0f z=%.0f mm") % (points[surface][0] - points["wing"][0], points[surface][1] - points["wing"][1])
                lines.append("%s (%s): %s%s" % (translate("AircraftSpec", AS.LABELS[surface]), s["profiles"][surface], ", ".join(
                    translate("AircraftWizard", "panel %d: span %.0f, chord %.0f to %.0f") % (i + 1, r["span"], r["root_chord"], r["tip_chord"]) for i, r in enumerate(rows)) + " [" + source + "]", at))
            lines.append(translate("AircraftWizard", "Points: %s") % (translate("AircraftWizard", "read on the profile") if s["points"] else translate("AircraftWizard", "proportions of the span")))
            problems = AS.checkSpec(s)
            if problems:
                lines.append("<span style='color:red'>%s</span>" % "; ".join(problems))
            return "<br>".join(lines)

        def _pageChanged(self, page_id):
            if page_id == 1 or page_id == 2:
                self._readPage1()
            if page_id == 2:
                self.summary.setHtml(self.describe())

        def validateCurrentPage(self):
            if self.currentId() == 0:
                self._readPage1()
                problems = AS.checkSpec(self.spec)
                if problems:
                    self.warn("\n".join(problems))
                    return False
            if self.currentId() == 2:
                return self.build() is not None  # a wrong spec keeps the wizard open on the last page
            return True

        def build(self):
            """Make the aircraft (Finish): the planforms and points of the spec, one undo step. The aircraft that held the plans is the aircraft."""
            self._readPage1()
            if self._plane is not None and not self._created and self._plane.Wings:
                if not self.confirm(translate("AircraftWizard", "Regenerating replaces the wing, the stabiliser and the fin of %s, with everything you added to them (structure, cavities): the plans stay. Continue?") % self._plane.Label):
                    return None
            try:
                self.result = AS.buildAircraft(self.doc, self.spec, self._plane)
            except AS.SpecError as exc:
                FreeCAD.Console.PrintError("%s\n" % exc)
                self.warn(str(exc))
                return None
            self.doc.recompute()
            self.alignPlans(self._plane)
            self._plane = None  # the aircraft is made: closing the wizard afterwards must not take it away
            return self.result

        def alignPlans(self, plane):
            """Move the plans so that they sit on the model: the root leading edge of the wing at the origin on the top plan and on the profile, the root of the wing on the
            nose-on plan (a separate undo step; nothing is done for a plan that was not read)."""
            from airplanedesign.undo import undoStep

            plans = PI.plans(self.doc, plane) if plane is not None else {}
            alignment = self.spec.get("alignment", {})
            origin = FreeCAD.Vector(0, 0, 0)
            with undoStep(self.doc, translate("AircraftWizard", "Align the plans on the aircraft")):
                if "top" in plans and "top" in alignment:
                    PS.moveTo(plans["top"], FreeCAD.Vector(*alignment["top"]), origin)
                if "side" in plans and "side" in alignment:
                    PS.moveTo(plans["side"], FreeCAD.Vector(*alignment["side"]), origin)
                if "front" in plans and "wing" in self.spec["points"]:
                    x, z = self.spec["points"]["wing"]
                    PS.moveTo(plans["front"], FreeCAD.Vector(x, 0, z), origin)
                    self.spec["points"] = {k: (p[0] - x, p[1] - z) for k, p in self.spec["points"].items()}  # the spec follows the plans, so that reopening does not move them twice
                    if "fin" in self.spec.get("origins", {}):
                        o = self.spec["origins"]["fin"]
                        self.spec["origins"]["fin"] = (o[0] - x, o[1], o[2] - z)
                if "top" in plans and "top" in alignment:
                    wing = alignment["top"]
                    for k in ("wing", "stabiliser", "vtail"):
                        if k in self.spec.get("origins", {}):
                            o = self.spec["origins"][k]
                            self.spec["origins"][k] = (o[0] - wing[0], o[1] - wing[1], o[2] - wing[2])
                self.spec.pop("alignment", None)
                if plane is not None:
                    import json

                    plane.AircraftSpec = json.dumps(self.spec)

        def discard(self):
            """Cancel: the aircraft the wizard made to hold the plans goes away with them."""
            plane, self._plane = self._plane, None
            if plane is None or not self._created:
                return  # nothing made by the wizard (an aircraft it was reopened on is not its to remove)
            try:
                for obj in list(plane.Group):
                    for child in list(getattr(obj, "Group", []) or []):
                        self.doc.removeObject(child.Name)
                    self.doc.removeObject(obj.Name)
                self.doc.removeObject(plane.Name)
            except Exception as exc:  # noqa: BLE001 - never raise out of a cancel
                FreeCAD.Console.PrintWarning("Aircraft wizard: the aircraft could not be removed (%s)\n" % exc)

    return Wizard()


_OPEN = []  # the wizards that are open (one at a time): a wizard is NOT modal, it hides itself while the 3D view is clicked


def openWizard(doc, parent=None, plane=None):
    """Open the wizard (``plane``: reopen it on that aircraft), not modal, and return it; when one is already open it is brought to the front and returned instead.
    A modal ``exec()`` is wrong here: the wizard hides itself while the plans are clicked, and a hidden dialog left in the modal state blocks the clicks."""
    from PySide import QtCore

    for existing in list(_OPEN):
        try:
            existing.show()
            existing.raise_()
            existing.activateWindow()
            return existing
        except RuntimeError:  # its window is gone
            _OPEN.remove(existing)
    wizard = makeWizard(doc, parent, plane)
    wizard.setWindowModality(QtCore.Qt.NonModal)
    wizard.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    _OPEN.append(wizard)
    wizard.finished.connect(lambda _result, w=wizard: _OPEN.remove(w) if w in _OPEN else None)
    wizard.show()
    return wizard


class CommandAircraftWizard:
    "Describe an aircraft, give its three views, and generate its wing and tail."

    def GetResources(self):
        return {
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignAircraftWizard", "Aircraft wizard..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignAircraftWizard", "Describe the aircraft (name, span, profiles, tail), give its three views if you have them, and generate "
                                         "the wing, the stabiliser and the fin (or a V tail)"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        openWizard(FreeCAD.ActiveDocument, FreeCADGui.getMainWindow())


class CommandEditAircraft:
    "Reopen the aircraft wizard on the selected aircraft, to change its description, its profiles or its shape and regenerate its surfaces."

    def GetResources(self):
        return {
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignAircraftEdit", "Edit the aircraft..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignAircraftEdit", "Reopen the aircraft wizard on the selected aircraft (made by the wizard) with what it was given: "
                                         "change the span, the profiles, the tail or the shape read on the plans, and regenerate the wing and the tail (the plans stay)"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from PySide import QtWidgets

        main = FreeCADGui.getMainWindow()
        title = translate("AircraftWizard", "Edit the aircraft")
        plane = PI.planeOfSelection()
        if plane is None:
            QtWidgets.QMessageBox.information(main, title, translate("AircraftWizard", "Select an aircraft (or something of it: a wing, a panel...) in the tree first."))
            return
        try:
            openWizard(FreeCAD.ActiveDocument, main, plane)
        except AS.SpecError as exc:
            QtWidgets.QMessageBox.information(main, title, str(exc))


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignAircraftWizard", CommandAircraftWizard())
    register("airPlaneDesignAircraftEdit", CommandEditAircraft())
