"""The rib editor: edit the profile of a rib (NACA code or .dat file), see it, and
apply it to this rib, to its panel or to the whole wing."""

__title__ = "FreeCAD airPlaneRib - rib editor"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import os

import FreeCAD
from PySide import QtCore, QtGui, QtWidgets

from freecad.AirPlaneDesign.core import profile as core
from freecad.AirPlaneDesign import theme
from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.core.airfoil_dat import write_dat_file
from freecad.AirPlaneDesign.paths import PROFILE_DIR, user_profile_dir

from . import ribProfile as RP


def bundledProfiles():
    """``[(label, path), ...]`` of the .dat files shipped with the workbench and of the ones the user saved."""
    found = []
    for root in (PROFILE_DIR, user_profile_dir()):
        for folder, _dirs, files in os.walk(root):
            for name in files:
                if name.lower().endswith(".dat"):
                    found.append((os.path.splitext(name)[0], os.path.join(folder, name)))
    return sorted(found, key=lambda t: t[0].lower())


# The widgets of the profile panel and of the rib editor that scenarios and tests find by ``objectName``.
OBJECT_NAMES = (
    "nacaRadio", "datRadio", "nacaEdit", "pointsSpin", "finiteBox", "datEdit", "browseButton", "searchEdit",
    "profileList", "saveButton", "chordSpin", "thicknessSpin", "sideCombo", "splineBox", "splitBox", "readout",
)


class ProfilePanel(QtWidgets.QWidget):
    """The profile settings and their preview: source (NACA code or .dat file), chord,
    thickness, spline options, drawing and read-out. Shared by the rib editor and the
    wing editor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # ---- profile source
        box = QtWidgets.QGroupBox(translate("RibEditor", "Profile"))
        grid = QtWidgets.QGridLayout(box)
        self.nacaRadio = QtWidgets.QRadioButton(translate("RibEditor", "NACA"))
        self.datRadio = QtWidgets.QRadioButton(translate("RibEditor", "File (.dat)"))
        grid.addWidget(self.nacaRadio, 0, 0)
        grid.addWidget(self.datRadio, 1, 0)
        self.nacaEdit = QtWidgets.QLineEdit()
        self.nacaEdit.setPlaceholderText(translate("RibEditor", "2412 or 23012"))
        self.pointsSpin = QtWidgets.QSpinBox()
        self.pointsSpin.setRange(5, 400)
        self.pointsSpin.setSuffix(translate("RibEditor", " points / surface"))
        self.finiteBox = QtWidgets.QCheckBox(translate("RibEditor", "Finite trailing edge"))
        naca_row = QtWidgets.QHBoxLayout()
        for w in (self.nacaEdit, self.pointsSpin, self.finiteBox):
            naca_row.addWidget(w)
        grid.addLayout(naca_row, 0, 1)
        self.datEdit = QtWidgets.QLineEdit()
        self.browseButton = QtWidgets.QPushButton("...")
        self.browseButton.setFixedWidth(32)
        dat_row = QtWidgets.QHBoxLayout()
        dat_row.addWidget(self.datEdit, 1)
        dat_row.addWidget(self.browseButton)
        grid.addLayout(dat_row, 1, 1)
        self.searchEdit = QtWidgets.QLineEdit()
        self.searchEdit.setPlaceholderText(translate("RibEditor", "Search the profiles shipped with the workbench and the ones you saved"))
        self.profileList = QtWidgets.QListWidget()
        self.profileList.setMaximumHeight(110)
        grid.addWidget(self.searchEdit, 2, 0, 1, 2)
        grid.addWidget(self.profileList, 3, 0, 1, 2)
        self.saveButton = QtWidgets.QPushButton(translate("RibEditor", "Save as .dat..."))
        self.saveButton.setToolTip(translate("RibEditor", "Save the profile shown here as a .dat file, to use it on other ribs or in other documents"))
        grid.addWidget(self.saveButton, 4, 0, 1, 2)
        outer.addWidget(box)

        # ---- rib settings
        form = QtWidgets.QFormLayout()
        self.chordSpin = QtWidgets.QDoubleSpinBox()
        self.chordSpin.setRange(0.1, 100000)
        self.chordSpin.setDecimals(2)
        self.chordSpin.setSuffix(" mm")
        self.thicknessSpin = QtWidgets.QDoubleSpinBox()
        self.thicknessSpin.setRange(0, 1000)
        self.thicknessSpin.setDecimals(2)
        self.thicknessSpin.setSuffix(" mm")
        self.sideCombo = QtWidgets.QComboBox()
        for side in core.SIDES:
            self.sideCombo.addItem(side)
        self.splineBox = QtWidgets.QCheckBox(translate("RibEditor", "Draw the outline as B-splines"))
        self.splitBox = QtWidgets.QCheckBox(translate("RibEditor", "One spline per side (upper / lower)"))
        form.addRow(translate("RibEditor", "Chord"), self.chordSpin)
        form.addRow(translate("RibEditor", "Thickness"), self.thicknessSpin)
        form.addRow(translate("RibEditor", "Thickness side"), self.sideCombo)
        form.addRow(self.splineBox)
        form.addRow(self.splitBox)
        outer.addLayout(form)

        # ---- preview and read-out
        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = QtWidgets.QGraphicsView(self.scene)
        self.view.setMinimumHeight(190)
        self.view.setRenderHint(QtGui.QPainter.Antialiasing)
        outer.addWidget(self.view, 1)
        self.readout = QtWidgets.QLabel("")
        self.readout.setWordWrap(True)
        outer.addWidget(self.readout)

        self._profiles = bundledProfiles()
        self._fillList("")
        # stable names for the tests and the automation (the texts change with the language)
        for name in OBJECT_NAMES:
            getattr(self, name).setObjectName(name)
        self.setObjectName("profilePanel")
        self._wire()

    def loadSpec(self, spec):
        """Put a ``core.profile`` spec (+ ``chord``) in the fields."""
        (self.nacaRadio if spec["source"] == "naca" else self.datRadio).setChecked(True)
        self.nacaEdit.setText(spec["naca"] if spec["source"] == "naca" else "")
        self.pointsSpin.setValue(spec["points"])
        self.finiteBox.setChecked(spec["finite_te"])
        self.datEdit.setText(spec["dat"])
        self.chordSpin.setValue(spec["chord"])
        self.thicknessSpin.setValue(spec["thickness"])
        self.sideCombo.setCurrentText(spec["thickness_side"])
        self.splineBox.setChecked(spec["use_spline"])
        self.splitBox.setChecked(spec["split_spline"])

    def _fillList(self, text):
        self.profileList.clear()
        for label, path in self._profiles:
            if text.lower() in label.lower():
                item = QtWidgets.QListWidgetItem(label)
                item.setData(QtCore.Qt.UserRole, path)
                self.profileList.addItem(item)

    def _wire(self):
        for w in (self.nacaEdit, self.datEdit):
            w.textChanged.connect(lambda _t: self.refresh())
        for w in (self.pointsSpin, self.chordSpin, self.thicknessSpin):
            w.valueChanged.connect(lambda _v: self.refresh())
        for w in (self.nacaRadio, self.datRadio, self.finiteBox, self.splineBox, self.splitBox):
            w.toggled.connect(lambda _c: self.refresh())
        self.searchEdit.textChanged.connect(self._fillList)
        self.profileList.itemClicked.connect(self._pick)
        self.browseButton.clicked.connect(self.browse)
        self.saveButton.clicked.connect(self.saveDat)

    def _pick(self, item):
        self.datRadio.setChecked(True)
        self.datEdit.setText(item.data(QtCore.Qt.UserRole))

    def browse(self):
        start = self.datEdit.text() if os.path.isfile(self.datEdit.text()) else os.path.join(PROFILE_DIR, "naca")
        name, _f = QtWidgets.QFileDialog.getOpenFileName(self, translate("RibEditor", "Profile"), start, translate("RibEditor", "Profiles (*.dat)"))
        if name:
            self.datRadio.setChecked(True)
            self.datEdit.setText(name)

    def saveDat(self):
        """Save the profile shown here as a ``.dat`` file (Selig format, unit chord). The file goes to the
        folder of the user's profiles by default, which the profile list searches; a wrong profile or an
        unwritable place is reported, nothing is half written."""
        spec = self.spec()
        try:
            points = core.points(spec)
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, translate("RibEditor", "Save as .dat"), str(exc))
            return None
        name = core.profile_name(spec)
        start = os.path.join(user_profile_dir(), name.replace(" ", "-").lower() + ".dat")
        path, _filter = QtWidgets.QFileDialog.getSaveFileName(
            self, translate("RibEditor", "Save the profile"), start, translate("RibEditor", "Profiles (*.dat)")
        )
        if not path:
            return None
        if not path.lower().endswith(".dat"):
            path += ".dat"
        try:
            write_dat_file(path, name, points)
        except OSError as exc:
            QtWidgets.QMessageBox.warning(self, translate("RibEditor", "Save as .dat"), "%s: %s" % (path, exc))
            return None
        FreeCAD.Console.PrintMessage("Profile %s saved to %s\n" % (name, path))
        self._profiles = bundledProfiles()
        self._fillList(self.searchEdit.text())
        return path

    def spec(self):
        """The settings in the dialog, as a ``core.profile`` spec (+ ``chord``)."""
        return {
            "source": "naca" if self.nacaRadio.isChecked() else "dat",
            "naca": self.nacaEdit.text().strip(),
            "points": self.pointsSpin.value(),
            "finite_te": self.finiteBox.isChecked(),
            "dat": self.datEdit.text().strip(),
            "use_spline": self.splineBox.isChecked(),
            "split_spline": self.splitBox.isChecked(),
            "thickness": self.thicknessSpin.value(),
            "thickness_side": self.sideCombo.currentText(),
            "chord": self.chordSpin.value(),
        }

    def error(self):
        return core.validate(self.spec())

    # ---------------------------------------------------------------- preview
    def refresh(self):
        if not hasattr(self, "readout"):
            return
        self.scene.clear()
        spec = self.spec()
        self.nacaEdit.setEnabled(self.nacaRadio.isChecked())
        self.pointsSpin.setEnabled(self.nacaRadio.isChecked())
        self.finiteBox.setEnabled(self.nacaRadio.isChecked())
        self.datEdit.setEnabled(self.datRadio.isChecked())
        problem = core.validate(spec)
        if problem:
            self.readout.setText("<span style='color:#c0392b'>%s</span>" % problem)
            return
        pts = core.points(spec)
        info = core.stats(pts)
        self._draw(pts, info)
        self.readout.setText(
            translate("RibEditor", "Thickness %.1f %% at %.0f %% of the chord · camber %.1f %% at %.0f %% · %d points · %.1f mm thick at this chord")
            % (100 * info["thickness"], 100 * info["x_thickness"], 100 * info["camber"], 100 * info["x_camber"], info["n"], info["thickness"] * spec["chord"])
        )

    def _draw(self, pts, info):
        width = 560.0
        text = theme.foreground(self.view.viewport())  # the colour that reads on what the view really shows (not the palette: see theme.py)
        outline = QtGui.QPen(text)
        outline.setWidthF(1.8)
        thin = QtGui.QPen(text)
        thin.setStyle(QtCore.Qt.DashLine)
        thin.setWidthF(0.7)

        def pt(x, z):
            return QtCore.QPointF(x * width, -z * width)

        self.scene.addPolygon(QtGui.QPolygonF([pt(x, z) for x, z in pts]), outline)
        self.scene.addLine(QtCore.QLineF(pt(0, 0), pt(1, 0)), thin)  # the chord
        i = min(range(len(pts)), key=lambda k: pts[k][0])
        upper, lower = sorted(pts[: i + 1]), sorted(pts[i:])
        ux, uz = [p[0] for p in upper], [p[1] for p in upper]
        lx, lz = [p[0] for p in lower], [p[1] for p in lower]
        mean = []
        for k in range(41):
            x = k / 40.0
            mean.append(pt(x, (core._interp(ux, uz, x) + core._interp(lx, lz, x)) / 2))
        self.scene.addPolygon(QtGui.QPolygonF(mean), thin)  # the camber line
        x = info["x_thickness"]
        self.scene.addLine(QtCore.QLineF(pt(x, core._interp(ux, uz, x)), pt(x, core._interp(lx, lz, x))), outline)  # the maximum thickness
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-12, -12, 12, 12))
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()  # drawn again once it is on screen: the colours are read from what is shown

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.scene.items():
            self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)



def profileIcon(rib, width=56, height=22, color=None):
    """A small drawing of the airfoil of ``rib`` (a ``QIcon``), or None when the profile cannot be drawn (a missing ``.dat``, a wrong code):
    the thumbnail of the *Ribs* list of the wing panel."""
    try:
        pts = core.points(RP.specOfRib(rib))
    except Exception:  # noqa: BLE001 - a thumbnail is never worth an error
        return None
    xs = [x for x, _z in pts]
    zs = [z for _x, z in pts]
    if not pts or max(xs) - min(xs) < 1e-9:
        return None
    pixmap = QtGui.QPixmap(width, height)
    pixmap.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    color = color if color is not None else QtWidgets.QApplication.palette().color(QtGui.QPalette.WindowText)
    painter.setPen(QtGui.QPen(color, 1.3))
    scale = (width - 4) / (max(xs) - min(xs))
    mid = (max(zs) + min(zs)) / 2
    poly = QtGui.QPolygonF([QtCore.QPointF(2 + (x - min(xs)) * scale, height / 2 - (z - mid) * scale) for x, z in pts])
    painter.drawPolygon(poly)
    painter.end()
    return QtGui.QIcon(pixmap)


def openRibEditor(rib, parent=None, report=None):
    """Open the rib editor on ``rib`` and wait for it. An error is **shown** (a message box and the report
    view), never left to the report view alone: the user must not double click and see nothing.
    ``report(title, text)`` replaces the message box (tests)."""
    import traceback

    try:
        editor = RibEditor(rib, parent)
        try:
            editor.exec_()
        finally:
            editor.deleteLater()  # a child of the main window: without this every double click leaves one behind
    except Exception as exc:
        FreeCAD.Console.PrintError("Rib editor: %s\n%s\n" % (exc, traceback.format_exc()))
        title = translate("RibEditor", "Rib editor")
        text = translate("RibEditor", "The rib editor could not open %s: %s (details in the report view)") % (rib.Label, exc)
        if report is not None:
            report(title, text)
        else:
            QtWidgets.QMessageBox.critical(parent, title, text)


class RibForm(QtWidgets.QWidget):
    """Edit the profile of ``rib``: the body of the rib editor. It is shown by the ``RibEditor`` dialog and, since 8.1.5, by the *Ribs* tab of the
    wing panel (the dock), so the same code serves both. ``applyNow`` applies the settings to the ribs chosen under *Apply to* as ONE undo step;
    a wrong setting is refused with a message and nothing changes. ``buttons=True`` adds its own *Apply* (the dock); the dialog has its
    own button box. ``setRib`` points the form at another rib."""

    def __init__(self, rib, parent=None, buttons=False):
        super().__init__(parent)
        self.rib = rib
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.banner = QtWidgets.QLabel("")
        self.banner.setWordWrap(True)
        outer.addWidget(self.banner)
        self.panel = ProfilePanel()
        outer.addWidget(self.panel, 1)

        # ---- scope
        scope_box = QtWidgets.QGroupBox(translate("RibEditor", "Apply to"))
        scope_row = QtWidgets.QHBoxLayout(scope_box)
        self.scopeButtons = {}
        for key, label in (
            ("rib", QT_TRANSLATE_NOOP("RibEditor", "This rib")),
            ("panel", QT_TRANSLATE_NOOP("RibEditor", "All the ribs of its panel")),
            ("wing", QT_TRANSLATE_NOOP("RibEditor", "The whole wing")),
        ):
            b = QtWidgets.QRadioButton(translate("RibEditor", label))
            self.scopeButtons[key] = b
            scope_row.addWidget(b)
        outer.addWidget(scope_box)

        polar_row = QtWidgets.QHBoxLayout()
        self.polarButton = QtWidgets.QPushButton(translate("RibEditor", "Polar..."))
        self.polarButton.setObjectName("polarButton")
        self.polarButton.setAutoDefault(False)
        self.polarButton.setToolTip(translate("RibEditor", "Lift and drag of the profile shown, computed by FlexFoil"))
        self.polarButton.clicked.connect(self.showPolar)
        polar_row.addWidget(self.polarButton)
        polar_row.addStretch(1)
        outer.addLayout(polar_row)

        self.applyButton = None
        if buttons:
            row = QtWidgets.QHBoxLayout()
            self.applyButton = QtWidgets.QPushButton(translate("RibEditor", "Apply"))
            row.addWidget(self.applyButton)
            row.addStretch(1)
            outer.addLayout(row)
            self.applyButton.clicked.connect(self.applyNow)

        self.banner.setObjectName("ribBanner")
        for key, button in self.scopeButtons.items():
            button.setObjectName("scope" + key.capitalize())  # scopeRib, scopePanel, scopeWing
            button.toggled.connect(lambda _checked: self._scopeChanged())
        self._load()
        self._scopeChanged()
        self.panel.refresh()

    def showPolar(self):
        """The polar of the profile as set in the panel, applied or not."""
        from freecad.AirPlaneDesign.analysis.polarDialog import PolarDialog

        problem = self.panel.error()
        if problem:
            QtWidgets.QMessageBox.warning(self, translate("RibEditor", "Polar..."), problem)
            return
        PolarDialog(self.panel.spec(), self).exec_()

    def __getattr__(self, name):
        # the profile widgets (nacaEdit, chordSpin, scene...) live in the panel
        panel = self.__dict__.get("panel")
        if panel is None or name.startswith("__"):
            raise AttributeError(name)
        return getattr(panel, name)

    def setRib(self, rib):
        """Show another rib (the form is reloaded: its profile, its banner, the scopes it allows)."""
        self.rib = rib
        self._load()
        self._scopeChanged()
        self.panel.refresh()

    # ---------------------------------------------------------------- state
    def _load(self):
        self.panel.chordSpin.setEnabled(True)  # a form is reused for another rib: undo what the last one switched off
        self.panel.chordSpin.setToolTip("")
        for button in self.scopeButtons.values():
            button.setEnabled(True)
        self.panel.loadSpec(RP.specOfRib(self.rib))
        panels = RP.panelsOf(self.rib)
        if panels:
            names = ", ".join(p.Label for p in panels)
            text = translate("RibEditor", "This rib belongs to %s: its chord and position follow the wing (edit the planform to change them). "
                "Its profile is the profile of the panel: apply it to the panel or to the whole wing.") % names
            if getattr(self.rib, "Blended", False):
                # the profile of a rib between the root and the tip rib comes from those two ribs
                text += " " + translate("RibEditor", "The root rib and the tip rib of the panel have different airfoils: the profile of this rib is "
                    "blended between theirs, change those two ribs.")
            self.banner.setText(text)
            self.panel.chordSpin.setEnabled(False)
            self.panel.chordSpin.setToolTip(translate("RibEditor", "Set by the wing"))
            self.scopeButtons["panel"].setChecked(True)
        else:
            wing = next((o for o in self.rib.InList if "WingPanels" in o.PropertiesList and getattr(o, "RootRib", None) is self.rib), None)
            if wing is not None:
                # the root rib of a wing: it can give its profile to the whole wing
                self.banner.setText(translate("RibEditor", "This is the root rib of %s: apply its profile to this rib or to the whole wing.") % wing.Label)
                self.scopeButtons["panel"].setEnabled(False)
                self.scopeButtons["wing"].setChecked(True)
            else:
                self.banner.setText("")
                self.scopeButtons["rib"].setChecked(True)
                for key in ("panel", "wing"):
                    self.scopeButtons[key].setEnabled(False)

    def scope(self):
        return next(k for k, b in self.scopeButtons.items() if b.isChecked())

    def _scopeChanged(self):
        """The thickness is set per panel, never for the whole wing: with the scope *whole wing* its fields are off."""
        whole = self.scopeButtons["wing"].isChecked()
        for widget in (self.panel.thicknessSpin, self.panel.sideCombo):
            widget.setEnabled(not whole)
            widget.setToolTip(translate("RibEditor", "The thickness is set per panel (or for one rib), not for the whole wing: choose \"This rib\" or \"All the ribs of its panel\"") if whole else "")

    def spec(self):
        return self.panel.spec()

    def error(self):
        return self.panel.error()

    def refresh(self):
        self.panel.refresh()

    # ---------------------------------------------------------------- actions
    def applyNow(self):
        """Apply the settings; a wrong setting is refused with a message, nothing changes."""
        problem = self.error()
        if problem:
            QtWidgets.QMessageBox.warning(self, translate("RibEditor", "Rib editor"), problem)
            return False
        try:
            changed = RP.apply(self.rib, self.spec(), self.scope())
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, translate("RibEditor", "Rib editor"), str(exc))
            return False
        except Exception as exc:  # not a wrong setting: say so, never leave the dialog silent
            import traceback

            FreeCAD.Console.PrintError("Rib editor: %s\n%s\n" % (exc, traceback.format_exc()))
            QtWidgets.QMessageBox.critical(self, translate("RibEditor", "Rib editor"), translate("RibEditor", "The profile could not be applied: %s (details in the report view)") % exc)
            return False
        FreeCAD.Console.PrintMessage("Rib editor: profile applied to %d rib(s)\n" % len(changed))
        return True


class RibEditor(QtWidgets.QDialog):
    """Edit the profile of ``rib``: a dialog around a ``RibForm``. *OK* / *Apply* apply the settings to the ribs chosen under *Apply to*; *Cancel*
    closes without touching anything. Every attribute of the form (``scopeButtons``, ``banner``, ``applyNow``, the profile widgets...) is reachable
    from the dialog."""

    def __init__(self, rib, parent=None):
        super().__init__(parent)
        self.rib = rib
        self.setWindowTitle(translate("RibEditor", "Rib editor - %s") % rib.Label)
        self.resize(640, 700)
        outer = QtWidgets.QVBoxLayout(self)
        self.form = RibForm(rib)
        outer.addWidget(self.form, 1)
        self.buttonBox = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Apply | QtWidgets.QDialogButtonBox.Cancel
        )
        outer.addWidget(self.buttonBox)
        self.setObjectName("ribEditor")
        for standard, name in ((QtWidgets.QDialogButtonBox.Ok, "okButton"), (QtWidgets.QDialogButtonBox.Apply, "applyButton"),
                               (QtWidgets.QDialogButtonBox.Cancel, "cancelButton")):
            self.buttonBox.button(standard).setObjectName(name)
        self.buttonBox.button(QtWidgets.QDialogButtonBox.Ok).clicked.connect(self._ok)
        self.buttonBox.button(QtWidgets.QDialogButtonBox.Apply).clicked.connect(self.form.applyNow)
        self.buttonBox.button(QtWidgets.QDialogButtonBox.Cancel).clicked.connect(self.reject)

    def __getattr__(self, name):
        form = self.__dict__.get("form")
        if form is None or name.startswith("__"):
            raise AttributeError(name)
        return getattr(form, name)

    def _ok(self):
        if self.form.applyNow():
            self.accept()
