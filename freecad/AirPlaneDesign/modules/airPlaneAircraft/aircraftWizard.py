"""The aircraft wizard (roadmap 0.8.4): *Air Plane Design > Aircraft wizard...*

Three pages:

1. **The aircraft**: name, description, target span, the profile of the wing, of the stabiliser and of the fin (a NACA code or a .dat file; plank profiles come later),
   the tail (conventional: stabiliser and fin; V tail: one surface turned by the angle of the V).
2. **The three views** (optional: without them the proportions of the span are used): cut the sheet, calibrate the plans on the span, click the main points on the
   profile (the nose, the leading edge of the root of the wing, of the stabiliser or V tail, of the fin) and, if you want the exact shape, read the planform of each
   surface. The aircraft is made when the first plan is added, because the plans live in its tree; cancelling the wizard removes it.
3. **The generation**: what will be made, then the wing, the tail and their frames, as one undo step.

The points are clicked with a ``PointCollector``: they are only collected, each can be redone from the list of the panel on the screen, and the step is applied when the
user validates (a scale, the main points, the rows of a surface); the wizard hides itself while the 3D view is clicked.
"""

__title__ = "AirPlaneDesign - aircraft wizard"

import math

import FreeCAD

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

try:
    import FreeCADGui
except ImportError:  # pragma: no cover - no interface
    FreeCADGui = None

from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI
from freecad.AirPlaneDesign.modules.airPlanePlans import planScale as PS
from . import aircraftSpec as AS
from . import wizardHelp as WH


def calibrationSteps(wizard):
    """The points of the scale step, ``[(plan, label)]`` in order: the two wing tips on the top plan and on the nose-on plan, then the nose and the end of the tail on the
    top plan and on the profile."""
    plans = wizard.plans()
    steps = []
    if "top" in plans:
        steps += [(plans["top"], translate("AircraftWizard", "Top plan: the first wing tip")), (plans["top"], translate("AircraftWizard", "Top plan: the other wing tip"))]
    if "side" in plans:
        steps += [(plans["side"], translate("AircraftWizard", "Nose-on plan: the first wing tip")), (plans["side"], translate("AircraftWizard", "Nose-on plan: the other wing tip"))]
    if "top" in plans and "front" in plans:
        steps += [(plans["top"], translate("AircraftWizard", "Top plan: the nose")), (plans["top"], translate("AircraftWizard", "Top plan: the end of the tail")),
                  (plans["front"], translate("AircraftWizard", "Profile: the nose")), (plans["front"], translate("AircraftWizard", "Profile: the end of the tail"))]
    return steps


def calibrationApply(wizard, steps, points):
    """Scale the plans with the points clicked (one call, when the user validates): the top plan and the nose-on plan on the span of page 1, the profile on the
    length the top plan gives. The points are turned into pixels of their plan first, so that scaling one plan does not move the points of the next."""
    from freecad.AirPlaneDesign.modules.airPlanePlans import planCommand as PC

    plans, span = wizard.plans(), wizard.spec["span"]
    pixels = [PS.pixelOf(plan, point) for (plan, _label), point in zip(steps, points)]
    i = 0

    def world(k):
        return PS.worldOf(steps[k][0], pixels[k])

    if "top" in plans:
        PC.calibrate(wizard.doc, plans["top"], world(i), world(i + 1), span)
        i += 2
    if "side" in plans:
        PC.calibrate(wizard.doc, plans["side"], world(i), world(i + 1), span)
        i += 2
    if "top" in plans and "front" in plans:
        length = PS.measure(world(i), world(i + 1))  # measured on the top plan, now scaled
        PC.calibrate(wizard.doc, plans["front"], world(i + 2), world(i + 3), length)


def _anchorNames(wizard):
    names = [("nose", translate("AircraftWizard", "the nose")), ("wing", translate("AircraftWizard", "the leading edge of the root of the wing"))]
    if wizard.spec["tail"] == "v":
        names.append(("vtail", translate("AircraftWizard", "the leading edge of the root of the V tail")))
    else:
        names += [("stabiliser", translate("AircraftWizard", "the leading edge of the root of the stabiliser")), ("fin", translate("AircraftWizard", "the leading edge of the root of the fin"))]
    return names


def anchorSteps(wizard):
    """The points of the main points step: the nose and the leading edge of the root of each surface, on the profile."""
    plans = wizard.plans()
    return [(plans["front"], translate("AircraftWizard", "Profile: click %s") % text) for _key, text in _anchorNames(wizard)]


def anchorApply(wizard, steps, points):
    """Keep (x, z) of each point (the roots are on the axis of the fuselage)."""
    for (key, _text), point in zip(_anchorNames(wizard), points):
        wizard.spec["points"][key] = (point.x, point.z)


def fuselageSteps(wizard, count):
    """The points of the outlines of the fuselage: its top and bottom line on the profile, the axis of the aircraft and one side on the top plan."""
    from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageTrace as FT

    plans = wizard.plans()
    return FT.outlineSteps(plans["front"], plans["top"], count)


def fuselageApply(wizard, count, points):
    top = [(p.x, p.z) for p in points[:count]]
    bottom = [(p.x, p.z) for p in points[count:2 * count]]
    axis = [(p.x, p.y) for p in points[2 * count:2 * count + 2]]
    side = [(p.x, p.y) for p in points[2 * count + 2:]]
    AS.checkAxis(side, axis)  # refused now, while the points can be redone
    wizard.spec["fuselage"]["outlines"] = {"top": top, "bottom": bottom, "side": side, "axis": axis}


def pixelsOf(steps, points):
    """The points as ``[view, column, row]`` of the image of their plan."""
    return [[plan.PlanView] + list(PS.pixelOf(plan, point)) for (plan, _label), point in zip(steps, points)]


def savedPoints(spec, key, what, steps):
    """The points clicked before for the step ``key``, as world points on the plans as they are now; None when there are none, or they answer another
    question (``what``: the surface and the number of points) or other views."""
    saved = (spec.get("picks") or {}).get(key)
    if not saved or saved.get("what") != what or [p[0] for p in saved["points"]] != [plan.PlanView for plan, _label in steps]:
        return None
    return [PS.worldOf(plan, (p[1], p[2])) for (plan, _label), p in zip(steps, saved["points"])]


def planformSteps(wizard, surface, panels):
    """The points of a shape step: leading and trailing edge of each station on the top plan (the profile for a fin), then, for a wing, a point per station on the nose-on plan."""
    from freecad.AirPlaneDesign.modules.airPlanePlans import planTrace as PT

    plans = wizard.plans()
    role = {"wing": "wing", "stabiliser": "stabiliser", "vtail": "stabiliser", "fin": "fin"}[surface]
    main, side, _axis = PT.surfacePlans(plans, role)
    where = translate("AircraftWizard", "Profile") if main.PlanView == "front" else translate("AircraftWizard", "Top plan")
    steps = [(main, "%s: %s" % (where, label)) for label in PT.stationLabels(panels)]
    if side is not None and surface == "wing":
        steps += [(side, translate("AircraftWizard", "Nose-on plan: the wing at station %d of %d") % (i + 1, panels + 1)) for i in range(panels + 1)]
    return steps


def axisOfTop(wizard, plans):
    """The y of the axis of the aircraft on the top plan, from the points of the scale step (the nose and the tail, else the middle of the two
    wing tips); None when the plans were not scaled that way."""
    saved = (wizard.spec.get("picks") or {}).get("scale") or {}
    tops = [PS.worldOf(plans["top"], (p[1], p[2])) for p in saved.get("points", []) if p[0] == "top"] if "top" in plans else []
    pair = tops[2:4] if len(tops) >= 4 else tops[:2]
    return sum(p.y for p in pair) / 2.0 if len(pair) == 2 else None


def planformApply(wizard, surface, panels, steps, points):
    """The rows of ``surface`` from the points clicked. ``PlanError`` (the points stay, the user redoes the wrong one) when they cannot make a surface."""
    from freecad.AirPlaneDesign.modules.airPlanePlans import planTrace as PT

    plans = wizard.plans()
    role = {"wing": "wing", "stabiliser": "stabiliser", "vtail": "stabiliser", "fin": "fin"}[surface]
    _main, side, axis = PT.surfacePlans(plans, role)
    count = 2 * (panels + 1)
    side_points = list(points[count:]) if (side is not None and surface == "wing") else None
    rows, report = PT.planformRows(list(points[:count]), side_points, axis=axis)
    origin, off, rise = report["origin"], 0.0, 0.0
    centre = axisOfTop(wizard, plans) if surface != "fin" else None
    if centre is not None:
        clicked = origin.y
        rows, origin, rise = PT.toAxis(rows, report, centre, 0.006 * float(wizard.spec["span"]))
        off = clicked - centre
    wizard.spec.setdefault("origins", {})[surface] = tuple(origin)  # the root leading edge, on the axis, on the plan this surface was read on
    if surface == "wing":  # where the root leading edge is on the top plan and a point of the root on the nose-on plan: the plans are aligned on them at the end
        wizard.spec["alignment"] = {"top": tuple(origin)}
        if side_points:
            root = side_points[0]  # the same point of the root, taken to the axis on the nose-on plan too
            wizard.spec["alignment"]["side"] = (root.x, root.y - off, root.z - rise)
    if surface == "vtail":  # the top view shows the projection of the halves: their length is longer by the angle of the V
        for row in rows:
            row["span"] /= math.cos(math.radians(float(wizard.spec["vangle"])))
    wizard.spec["planforms"][surface] = rows


def makeWizard(doc, parent=None, plane=None):
    """The wizard (a ``QWizard``) for the document ``doc``. ``plane``: an aircraft the wizard made before (its spec is kept in it): the wizard reopens on it, with what it
    was given, and *Regenerate* replaces its surfaces (its plans stay). ``AS.SpecError`` when the aircraft has no spec."""
    from PySide import QtWidgets

    class Wizard(QtWidgets.QWizard):
        def __init__(self):
            super().__init__(parent)
            self.setWindowTitle(translate("AircraftWizard", "Aircraft wizard"))
            self.resize(760, 620)
            self.doc = doc
            self._done = set()  # the steps of page 2 that are done
            self.messages = []  # what the wizard told the user (a test can read it; the box is shown unless ``quiet``)
            self.versionChoice = "overwrite"  # what ``askVersion`` answers when ``quiet``
            self.quiet = False
            self.spec = AS.newSpec()
            self._plane = None
            self._created = False  # the wizard made the aircraft (Cancel removes it); False for one it was reopened on
            self.collector = None
            self.addPage(self._describePage())
            self.addPage(self._plansPage())
            self.addPage(self._fuselagePage())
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

        def askVersion(self, plane):
            """Finish on an aircraft that is already built: ``"new"`` (another aircraft, this one kept), ``"overwrite"`` or None (nothing is done)."""
            text = translate("AircraftWizard", "%s is already built. Make a new aircraft and keep this one, or overwrite it? Overwriting replaces the wing, the stabiliser and the fin, with everything you added to them (structure, cavities): the plans stay.") % plane.Label
            if self.spec["fuselage"]["make"]:
                text += " " + translate("AircraftWizard", "The fuselage is made again too.")
            self.messages.append(text)
            if self.quiet:
                return self.versionChoice
            box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, self.windowTitle(), text, parent=self)
            new = box.addButton(translate("AircraftWizard", "New aircraft"), QtWidgets.QMessageBox.AcceptRole)
            over = box.addButton(translate("AircraftWizard", "Overwrite"), QtWidgets.QMessageBox.DestructiveRole)
            box.addButton(QtWidgets.QMessageBox.Cancel)
            box.setDefaultButton(new)
            box.exec()
            return "new" if box.clickedButton() is new else "overwrite" if box.clickedButton() is over else None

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
            fuselage = spec["fuselage"]
            self.makeFuselage.setChecked(bool(fuselage["make"]))
            self.wingPosition.setCurrentIndex(max(self.wingPosition.findData(fuselage["position"]), 0))
            self.cutSeats.setChecked(bool(fuselage["seats"]))
            self.makeStructure.setChecked(bool(fuselage["structure"]))
            self.spinnerSpin.setValue(float(fuselage.get("spinner", 0.0)))
            self.spinnerDiameterSpin.setValue(float(fuselage.get("spinner_diameter", 0.0)))
            self._mark("fuselage", bool(fuselage.get("outlines")))
            outlines = (spec.get("picks") or {}).get("fuselage")
            if outlines:
                self.outlinePoints.setValue(max(3, (len(outlines["points"]) - 2) // 3))
            (self.vtail if spec["tail"] == "v" else self.conventional).setChecked(True)
            moving = spec.get("moving", {})
            self.ailerons.setChecked("aileron" in (moving.get("wing") or []))
            self.flaps.setChecked("flap" in (moving.get("wing") or []))
            for key, saved in (("stabiliser", "vtail" if spec["tail"] == "v" else "stabiliser"), ("fin", "fin")):
                self.tailParts[key].setCurrentIndex(max(self.tailParts[key].findData(moving.get(saved, "")), 0))
            from freecad.AirPlaneDesign.modules.airPlanePlans import sheetCut as SC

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
            self.ailerons = QtWidgets.QCheckBox(translate("AircraftWizard", "Ailerons"))
            self.flaps = QtWidgets.QCheckBox(translate("AircraftWizard", "Flaps"))
            parts = QtWidgets.QHBoxLayout()
            parts.addWidget(self.ailerons)
            parts.addWidget(self.flaps)
            parts.addStretch(1)
            form.addRow(translate("AircraftWizard", "Moving parts of the wing"), parts)
            self.tailParts = {}
            for key, surface_kind in (("stabiliser", ("elevator", translate("AircraftWizard", "Elevator"))), ("fin", ("rudder", translate("AircraftWizard", "Rudder")))):
                combo = QtWidgets.QComboBox()
                combo.addItem(translate("AircraftWizard", "Fixed"), "")
                combo.addItem(surface_kind[1], surface_kind[0])
                combo.addItem(translate("AircraftWizard", "All-moving"), "allmoving")
                self.tailParts[key] = combo
            self.stabPartLabel = QtWidgets.QLabel()
            self.finPartLabel = QtWidgets.QLabel(translate("AircraftWizard", "Fin"))
            form.addRow(self.stabPartLabel, self.tailParts["stabiliser"])
            form.addRow(self.finPartLabel, self.tailParts["fin"])
            self.vtail.toggled.connect(self._tailChanged)
            self._tailChanged()
            return page

        def _tailChanged(self):
            v = self.vtail.isChecked()
            self.stabLabel.setText(translate("AircraftWizard", "Profile of the V tail") if v else translate("AircraftWizard", "Profile of the stabiliser"))
            self.finLabel.setVisible(not v)
            self.profileEdits["fin"].setVisible(not v)
            self.vangle.setEnabled(v)
            self.stabPartLabel.setText(translate("AircraftWizard", "V tail") if v else translate("AircraftWizard", "Stabiliser"))
            self.finPartLabel.setVisible(not v)
            self.tailParts["fin"].setVisible(not v)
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
            stab = self.tailParts["stabiliser"].currentData()
            s["moving"] = {"wing": [kind for kind, box in (("aileron", self.ailerons), ("flap", self.flaps)) if box.isChecked()],
                           "stabiliser": stab, "vtail": stab, "fin": self.tailParts["fin"].currentData()}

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
                from freecad.AirPlaneDesign.modules.airPlanePlane import planeCommand as PLC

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
                need = {"scale": ("top",), "points": ("front",), "wing": (), "tail": (), "fin": (), "fuselage": ("front", "top"), "proposal": ("front", "top"), "spinner": ("front",)}[key]
                self.plane()
                plans = self.plans()
                surface = {"wing": "wing", "tail": "vtail" if self.spec["tail"] == "v" else "stabiliser", "fin": "fin"}.get(key)
                if surface == "fin" and self.spec["tail"] == "v":
                    self.inform(translate("AircraftWizard", "A V tail has no fin."))
                    return False
                lacking = [v for v in need if v not in plans]
                if surface:
                    try:
                        from freecad.AirPlaneDesign.modules.airPlanePlans import planTrace as PT

                        PT.surfacePlans(plans, {"wing": "wing", "stabiliser": "stabiliser", "vtail": "stabiliser", "fin": "fin"}[surface])
                    except PI.PlanError as exc:
                        lacking = [str(exc)]
                if lacking or not plans:
                    self.inform(translate("AircraftWizard", "The plan this step needs is not there: cut the three-view sheet first (step a)."))
                    return False
                if surface:
                    before = str((self.spec.get("picks") or {}).get(key, {}).get("what", "")).partition(":")[2]
                    panels, ok = QtWidgets.QInputDialog.getInt(self, self.windowTitle(), translate("AircraftWizard", "Number of panels to read:"), int(before or (2 if surface == "wing" else 1)), 1, 20)
                    if not ok:
                        return False
                    steps = planformSteps(self, surface, panels)
                    last_on_top = 2 * (panels + 1) - 1  # then the nose-on plan: the user adjusts the outline first
                    return self._run(steps, lambda points: planformApply(self, surface, panels, steps, points), key, "%s:%d" % (surface, panels), PT.planformOutline(panels),
                                     pauses=(last_on_top,) if len(steps) > last_on_top + 1 else ())
                if key == "scale":
                    steps = calibrationSteps(self)
                    return self._run(steps, lambda points: calibrationApply(self, steps, points), key)
                if key in ("fuselage", "proposal") and self.proposal is None and not self.spinnerSpin.value() and "front" in plans and self.askSpinnerFirst():
                    return self._spinnerThen(plans, key)
                if key == "fuselage":
                    count = self.outlinePoints.value()
                    steps = fuselageSteps(self, count)
                    from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageTrace as FT

                    proposal, self.proposal = self.proposal, None
                    return self._run(steps, lambda points: fuselageApply(self, count, points), key, "outlines", FT.symmetry(count), proposal)
                if key == "spinner":
                    from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageTrace as FT

                    return self._run(FT.spinnerSteps(plans["front"]), self._readSpinner, key, "spinner")
                if key == "proposal":
                    return self._propose(plans)
                steps = anchorSteps(self)
                return self._run(steps, lambda points: anchorApply(self, steps, points), key)
            except PI.PlanError as exc:
                self.warn(str(exc))
                return False

        def _cutSheet(self):
            from freecad.AirPlaneDesign.modules.airPlanePlans import sheetCut as SC
            from freecad.AirPlaneDesign.modules.airPlanePlans import sheetWizard as SW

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

        def askSpinnerFirst(self):
            """Whether the spinner is to be read before the fuselage, none being given: it is a part of its own."""
            answer = QtWidgets.QMessageBox.question(self, self.windowTitle(), translate("AircraftWizard", "No propeller spinner is given. Read it on the profile first, so that it is not part of the fuselage? (No: a glider, or no spinner)"))
            return answer == QtWidgets.QMessageBox.Yes

        def _spinnerThen(self, plans, key):
            """The points of the spinner, then the step ``key``."""
            from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageTrace as FT

            from PySide import QtCore

            def finish(points):
                self._readSpinner(points)
                self._mark("spinner")
                if self.spinnerSpin.value():
                    QtCore.QTimer.singleShot(0, lambda: self.runStep(key))  # once this panel is gone

            return self._run(FT.spinnerSteps(plans["front"]), finish, "spinner", "spinner")

        def _propose(self, plans):
            """The nose and the tail on both plans, then the outlines step with its points already on the drawing."""
            from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageTrace as FT

            from PySide import QtCore

            count = self.outlinePoints.value()

            def finish(ends):
                self.proposal = FT.proposedPoints(plans["front"], plans["top"], ends, count, self.spinnerSpin.value())
                QtCore.QTimer.singleShot(0, lambda: self.runStep("fuselage"))  # once this panel is gone

            return self._run(FT.endsSteps(plans["front"], plans["top"]), finish, "proposal", "ends")

        def _readSpinner(self, points):
            """Its length and its diameter, which can then be typed over."""
            from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageTrace as FT

            self.spinnerSpin.setValue(FT.spinnerLength(points))
            self.spinnerDiameterSpin.setValue(FT.spinnerDiameter(points))

        def _run(self, steps, finish, key, what="", draw=None, initial=None, pauses=()):
            """Collect the points ``steps`` of the step ``key`` (the wizard hides itself); ``finish(points)`` applies them when the user validates."""
            from freecad.AirPlaneDesign.modules.airPlanePlans.pointCollector import PointCollector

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

            def apply(points):
                pixels = pixelsOf(steps, points)  # before ``finish``: it may scale the plans
                finish(points)
                self.spec.setdefault("picks", {})[key] = {"what": what, "points": pixels}

            self.hide()
            title = self.steps[key][0].text().rstrip(".")
            self.collector = PointCollector(FreeCADGui.ActiveDocument.ActiveView, steps, apply, prompt, back, finished, title=title,
                                            explanation=WH.stepExplanation(key), main=main, initial=initial or savedPoints(self.spec, key, what, steps), draw=draw, pauses=pauses)
            return True

        # ------------------------------------------------------------------ page 3
        def _fuselagePage(self):
            page = QtWidgets.QWizardPage()
            page.setTitle(translate("AircraftWizard", "3. The fuselage"))
            form = QtWidgets.QFormLayout(page)
            self.makeFuselage = QtWidgets.QCheckBox(translate("AircraftWizard", "Make the fuselage"))
            self.makeFuselage.setChecked(True)
            form.addRow(self.makeFuselage)
            self.wingPosition = QtWidgets.QComboBox()
            for text, value in ((translate("AircraftWizard", "High"), "high"), (translate("AircraftWizard", "Middle"), "mid"), (translate("AircraftWizard", "Low"), "low")):
                self.wingPosition.addItem(text, value)
            self.wingPosition.setCurrentIndex(2)
            form.addRow(translate("AircraftWizard", "Wing on the fuselage"), self.wingPosition)
            self.cutSeats = QtWidgets.QCheckBox(translate("AircraftWizard", "Cut the seats of the wing and the tail"))
            self.cutSeats.setChecked(True)
            form.addRow(self.cutSeats)
            self.makeStructure = QtWidgets.QCheckBox(translate("AircraftWizard", "Formers and stringers (traditional build)"))
            self.makeStructure.setChecked(True)
            form.addRow(self.makeStructure)
            self.spinnerSpin = QtWidgets.QDoubleSpinBox()
            self.spinnerSpin.setRange(0.0, 2000.0)
            self.spinnerSpin.setSuffix(" mm")
            self.spinnerSpin.setSpecialValueText(translate("AircraftWizard", "none"))
            form.addRow(translate("AircraftWizard", "Propeller spinner"), self.spinnerSpin)
            self.spinnerDiameterSpin = QtWidgets.QDoubleSpinBox()
            self.spinnerDiameterSpin.setRange(0.0, 2000.0)
            self.spinnerDiameterSpin.setSuffix(" mm")
            self.spinnerDiameterSpin.setSpecialValueText(translate("AircraftWizard", "that of the fuselage"))
            form.addRow(translate("AircraftWizard", "Spinner diameter"), self.spinnerDiameterSpin)

            def step(key, text, tip=""):
                button, status = QtWidgets.QPushButton(text), QtWidgets.QLabel(translate("AircraftWizard", "not done"))
                button.setToolTip(tip)
                line = QtWidgets.QHBoxLayout()
                line.addWidget(button, 2)
                line.addWidget(status, 1)
                form.addRow(line)
                self.steps[key] = (button, status)
                button.clicked.connect(lambda _c=False: self.runStep(key))

            self.proposal = None
            step("spinner", translate("AircraftWizard", "Read the propeller spinner on the profile..."))
            self.outlinePoints = QtWidgets.QSpinBox()
            self.outlinePoints.setRange(3, 30)
            self.outlinePoints.setValue(10)
            form.addRow(translate("AircraftWizard", "Points on each line"), self.outlinePoints)
            step("proposal", translate("AircraftWizard", "Preposition the points on the plans..."),
                 translate("AircraftWizard", "Click the nose and the end of the fuselage (before the rudder) on each plan: the points are placed on the drawing, for you to correct"))
            button = QtWidgets.QPushButton(translate("AircraftWizard", "Read the outlines of the fuselage..."))
            button.setToolTip(translate("AircraftWizard", "Optional: without them the fuselage is a plain one, to shape afterwards"))
            status = QtWidgets.QLabel(translate("AircraftWizard", "not done"))
            row = QtWidgets.QHBoxLayout()
            row.addWidget(button, 2)
            row.addWidget(status, 1)
            form.addRow(row)
            self.steps["fuselage"] = (button, status)
            button.clicked.connect(lambda _c=False: self.runStep("fuselage"))
            self.makeFuselage.toggled.connect(self._fuselageToggled)
            return page

        def _fuselageToggled(self, on):
            for widget in (self.wingPosition, self.cutSeats, self.makeStructure, self.spinnerSpin, self.spinnerDiameterSpin, self.outlinePoints, *(self.steps[k][0] for k in ("fuselage", "spinner", "proposal"))):
                widget.setEnabled(on)

        def _readFuselagePage(self):
            self.spec["fuselage"].update(make=self.makeFuselage.isChecked(), position=self.wingPosition.currentData(), seats=self.cutSeats.isChecked(),
                                         structure=self.makeStructure.isChecked(), spinner=self.spinnerSpin.value(),
                                         spinner_diameter=self.spinnerDiameterSpin.value())

        # ------------------------------------------------------------------ page 4
        def _generatePage(self):
            page = QtWidgets.QWizardPage()
            page.setTitle(translate("AircraftWizard", "4. The generation"))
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
            fuselage = s["fuselage"]
            if fuselage["make"]:
                shape = translate("AircraftWizard", "read on the plans") if fuselage.get("outlines") else translate("AircraftWizard", "proportions of the span")
                lines.append("%s [%s]%s" % (translate("Fuselage", "Fuselage"), shape,
                                            translate("AircraftWizard", ", with formers and stringers") if fuselage["structure"] else ""))
            problems = AS.checkSpec(s)
            if problems:
                lines.append("<span style='color:red'>%s</span>" % "; ".join(problems))
            return "<br>".join(lines)

        def _pageChanged(self, page_id):
            if page_id in (1, 2, 3):
                self._readPage1()
            if page_id == 3:
                self._readFuselagePage()
                self.summary.setHtml(self.describe())

        def validateCurrentPage(self):
            if self.currentId() == 0:
                self._readPage1()
                problems = AS.checkSpec(self.spec)
                if problems:
                    self.warn("\n".join(problems))
                    return False
            if self.currentId() == 3:
                return self.build() is not None  # a wrong spec keeps the wizard open on the last page
            return True

        def build(self):
            """Make the aircraft (Finish): the planforms and points of the spec, one undo step. The aircraft that held the plans is the aircraft."""
            self._readPage1()
            self._readFuselagePage()
            choice = "overwrite"
            if self._plane is not None and not self._created and self._plane.Wings:
                choice = self.askVersion(self._plane)
                if choice is None:
                    return None
            try:
                make = AS.newVersion if choice == "new" else AS.buildAircraft
                self.result = make(self.doc, self.spec, self._plane)
            except AS.SpecError as exc:
                FreeCAD.Console.PrintError("%s\n" % exc)
                self.warn(str(exc))
                return None
            self.doc.recompute()
            self.alignPlans(self.result["plane"])
            if self.result["warnings"]:  # the aircraft is there: say which moving part could not be cut
                self.warn("\n".join(self.result["warnings"]))
            self._plane = None  # the aircraft is made: closing the wizard afterwards must not take it away
            return self.result

        def alignPlans(self, plane):
            """Move the plans so that they sit on the model: the root leading edge of the wing at the origin on the top plan and on the profile, the root of the wing on the
            nose-on plan (a separate undo step; nothing is done for a plan that was not read)."""
            from freecad.AirPlaneDesign.undo import undoStep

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
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignAircraftWizard", CommandAircraftWizard())
    register("airPlaneDesignAircraftEdit", CommandEditAircraft())
