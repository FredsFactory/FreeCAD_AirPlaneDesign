"""The wing editor (double click on a wing): four tabs.

1. **Profile**: the profile choice and its main parameters, applied to every rib of the wing.
2. **Planform**: classic (straight edges) or elliptic (both edges, trailing edge only,
   leading edge only), redrawn in the wing sketches.
3. **Ribs**: the number of intermediate ribs of each wing panel.
4. **Structure**: spars, wing key and combs (the same panel as the *Wing structure* dialog;
   its changes apply at once).

*Apply* / *OK* make the changes of the tabs that were touched, one undo step each."""

__title__ = "FreeCAD airPlaneWing - wing editor"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import FreeCAD
from PySide import QtCore, QtWidgets

from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlaneRib import ribProfile as RP
from freecad.AirPlaneDesign.modules.airPlaneRib.ribEditor import ProfilePanel

from . import planform as PF

KEEP = "keep"


def panelSpan(panel):
    """Length of a panel along the span (mm), from its ribs."""
    ys = [r.Placement.Base.y for r in panel.Ribs]
    return (max(ys) - min(ys)) if ys else 0.0


class OlderWing(Exception):
    """The wing was made with an older release: its panels hold no rib list, the editor cannot work on it."""

    def __init__(self, wing):
        super().__init__(wing.Label)
        self.wing = wing


def openWingEditor(wing, parent=None, report=None):
    """Open the wing editor on ``wing`` and wait for it. What cannot be opened is **said**, never
    silently ignored: an older wing gets an explanation and the conversion is offered, any other
    error is shown in a message box (and written to the report view). ``report(title, text)`` replaces
    the message box (tests)."""
    import traceback

    import FreeCAD

    def say(text, critical=False):
        title = translate("WingEditor", "Wing editor")
        if report is not None:
            report(title, text)
        elif critical:
            QtWidgets.QMessageBox.critical(parent, title, text)
        else:
            QtWidgets.QMessageBox.information(parent, title, text)

    try:
        WingEditor(wing, parent).exec_()
    except OlderWing:
        say(translate("WingEditor", "%s was made with an older release (one sketch per panel, no rib list): the wing editor cannot open it. "
                      "Use the menu Air Plane Design > Convert wing to single sketches (some very old wings cannot be converted); "
                      "you can still edit each rib by double-clicking it.") % wing.Label)
    except Exception as exc:
        FreeCAD.Console.PrintError("Wing editor: %s\n%s\n" % (exc, traceback.format_exc()))
        say(translate("WingEditor", "The wing editor could not open %s: %s (details in the report view)") % (wing.Label, exc), critical=True)


class WingEditor(QtWidgets.QDialog):
    def __init__(self, wing, parent=None):
        super().__init__(parent)
        self.wing = wing
        self.root = RP.wingRoot(wing)  # the wing's root rib (the lowest rib of a converted wing)
        if self.root is None:
            raise OlderWing(wing)
        self.setWindowTitle(translate("WingEditor", "Wing editor - %s") % wing.Label)
        self.resize(700, 760)
        outer = QtWidgets.QVBoxLayout(self)
        self.summary = QtWidgets.QLabel("")
        self.summary.setWordWrap(True)
        outer.addWidget(self.summary)
        self.tabs = QtWidgets.QTabWidget()
        outer.addWidget(self.tabs, 1)
        self.tabs.addTab(self._profilePage(), translate("WingEditor", "Profile"))
        self.tabs.addTab(self._planformPage(), translate("WingEditor", "Planform"))
        self.tabs.addTab(self._ribsPage(), translate("WingEditor", "Ribs"))
        self.structure = None
        self.structurePage = QtWidgets.QWidget()
        QtWidgets.QVBoxLayout(self.structurePage)
        self.tabs.addTab(self.structurePage, translate("WingEditor", "Structure"))
        self.tabs.currentChanged.connect(self._tabChanged)
        self.buttonBox = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Apply | QtWidgets.QDialogButtonBox.Cancel
        )
        outer.addWidget(self.buttonBox)
        self.buttonBox.button(QtWidgets.QDialogButtonBox.Ok).clicked.connect(self._ok)
        self.buttonBox.button(QtWidgets.QDialogButtonBox.Apply).clicked.connect(self.applyNow)
        self.buttonBox.button(QtWidgets.QDialogButtonBox.Cancel).clicked.connect(self.reject)
        self.refreshSummary()

    # ------------------------------------------------------------------ pages
    def _profilePage(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        note = QtWidgets.QLabel(
            translate("WingEditor", "The profile below is given to every rib of the wing. The chords and positions of the ribs "
            "follow the planform (next tab). The thickness of the ribs is set per panel, in the Ribs tab.")
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.profile = ProfilePanel()
        self.initialSpec = RP.specOfRib(self.root)
        self.profile.loadSpec(self.initialSpec)
        self.profile.chordSpin.setEnabled(False)
        self.profile.chordSpin.setToolTip(translate("WingEditor", "Set by the planform"))
        for widget in (self.profile.thicknessSpin, self.profile.sideCombo):  # per panel, not for the whole wing
            widget.setEnabled(False)
            widget.setToolTip(translate("WingEditor", "Set per panel, in the Ribs tab"))
        self.profile.refresh()
        layout.addWidget(self.profile, 1)
        return page

    def _planformPage(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        self.shapeCombo = QtWidgets.QComboBox()
        self.shapeCombo.addItem(translate("WingEditor", "Keep the current edges"), KEEP)
        for key, label in PF.SHAPES.items():
            self.shapeCombo.addItem(translate("Planform", label), key)
        layout.addWidget(QtWidgets.QLabel(translate("WingEditor", "Planform of the wing")))
        layout.addWidget(self.shapeCombo)
        self.planformInfo = QtWidgets.QLabel("")
        self.planformInfo.setWordWrap(True)
        layout.addWidget(self.planformInfo)
        text = QtWidgets.QLabel(
            translate("WingEditor", "<b>Straight</b> joins the stations of the wing with lines (a classic trapezoidal wing). "
            "<b>Elliptic</b> redraws the leading and trailing edges as one ellipse through the root chord and the "
            "semi-span, cut at the stations of the panels; the other two keep one edge as it is. "
            "The leading and trailing edge sketches are rewritten (one undo step); the number of ribs of each panel is "
            "kept: change it in the next tab.")
        )
        text.setWordWrap(True)
        layout.addWidget(text)
        layout.addStretch(1)
        try:
            ys = PF.stations(self.wing)
            c0 = float(self.root.Chord)
            self.planformInfo.setText(translate("WingEditor", "Root chord %.1f mm, semi-span %.1f mm, %d panel(s).") % (c0, ys[-1] - ys[0], len(self.wing.WingPanels)))
        except Exception as exc:
            self.planformInfo.setText(translate("WingEditor", "The planform cannot be changed: %s") % exc)
            self.shapeCombo.setEnabled(False)
        return page

    def _ribsPage(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.addWidget(QtWidgets.QLabel(translate("WingEditor", "Intermediate ribs of each panel (between its root rib and its tip rib)")))
        self.ribsTable = QtWidgets.QTableWidget(0, 4)
        self.ribsTable.setHorizontalHeaderLabels([translate("WingEditor", "Panel"), translate("WingEditor", "Span (mm)"), translate("WingEditor", "Intermediate ribs"),
                                                  translate("WingEditor", "Rib thickness (mm)")])
        self.ribsTable.horizontalHeader().setStretchLastSection(True)
        self.ribsTable.verticalHeader().hide()
        self.ribSpins = []
        self.initialRibs = []
        self.thicknessSpins = []
        self.initialThickness = []
        for row, panel in enumerate(self.wing.WingPanels):
            self.ribsTable.insertRow(row)
            self.ribsTable.setItem(row, 0, QtWidgets.QTableWidgetItem(panel.Label))
            self.ribsTable.setItem(row, 1, QtWidgets.QTableWidgetItem("%.1f" % panelSpan(panel)))
            for col in (0, 1):
                item = self.ribsTable.item(row, col)
                item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
            spin = QtWidgets.QSpinBox()
            spin.setRange(0, 200)
            count = int(panel.IntermediateRibs) if "IntermediateRibs" in panel.PropertiesList else max(0, len(panel.Ribs) - 2)
            spin.setValue(count)
            self.ribsTable.setCellWidget(row, 2, spin)
            self.ribSpins.append(spin)
            self.initialRibs.append(count)
            thick = QtWidgets.QDoubleSpinBox()  # per panel: the thickness of the ribs of this panel
            thick.setRange(0.0, 50.0)
            thick.setDecimals(2)
            thick.setSingleStep(0.5)
            value = float(panel.RibThickness) if "RibThickness" in panel.PropertiesList else 0.0
            thick.setValue(value)
            thick.setEnabled("RibThickness" in panel.PropertiesList)
            thick.setObjectName("ribThickness%d" % row)
            thick.setToolTip(translate("WingEditor", "Thickness of the ribs of this panel (0 = flat profiles). The junction rib shared with the previous panel keeps the thickness of the previous panel"))
            self.ribsTable.setCellWidget(row, 3, thick)
            self.thicknessSpins.append(thick)
            self.initialThickness.append(value)
        layout.addWidget(self.ribsTable, 1)
        row = QtWidgets.QHBoxLayout()
        self.allSpin = QtWidgets.QSpinBox()
        self.allSpin.setRange(0, 200)
        self.allSpin.setValue(4)
        self.allButton = QtWidgets.QPushButton(translate("WingEditor", "Same number for every panel"))
        self.allButton.clicked.connect(lambda: [s.setValue(self.allSpin.value()) for s in self.ribSpins])
        row.addWidget(self.allSpin)
        row.addWidget(self.allButton)
        row.addStretch(1)
        layout.addLayout(row)
        self.ribsTotal = QtWidgets.QLabel("")
        layout.addWidget(self.ribsTotal)
        for spin in self.ribSpins:
            spin.valueChanged.connect(lambda _v: self._updateTotal())
        self._updateTotal()
        return page

    def _tabChanged(self, index):
        if self.tabs.widget(index) is self.structurePage:
            self.showStructure()

    def showStructure(self):
        """Build the structure panel the first time its tab is shown (opening it adds the
        structure list to the wing, which the other tabs do not need)."""
        if self.structure is not None:
            return self.structure
        from freecad.AirPlaneDesign.modules.airPlaneStructure import structure as ST
        from freecad.AirPlaneDesign.modules.airPlaneStructure.structureEditor import StructurePanel

        ST.addStructureProperty(self.wing)
        layout = self.structurePage.layout()
        note = QtWidgets.QLabel(translate("WingEditor", "Spars, wing key and combs cut the ribs. Changes on this tab apply at once (one undo step each)."))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.structure = StructurePanel(self.wing)
        layout.addWidget(self.structure, 1)
        return self.structure

    def _updateTotal(self):
        total = sum(s.value() for s in self.ribSpins) + len(self.ribSpins) + 1
        self.ribsTotal.setText(translate("WingEditor", "%d ribs in the wing, root and tip ribs included.") % total)

    def refreshSummary(self):
        wing = self.wing
        try:
            ys = PF.stations(wing)
            span = "%.0f mm" % (ys[-1] - ys[0])
        except Exception:
            span = "?"
        self.summary.setText(
            translate("WingEditor", "%s: %d panel(s), semi-span %s, root chord %.0f mm, profile %s.")
            % (wing.Label, len(wing.WingPanels), span, float(self.root.Chord), self.root.RibProfil)
        )

    # ------------------------------------------------------------------ what changed
    def profileChanged(self):
        spec = self.profile.spec()
        return any(spec[k] != self.initialSpec[k] for k in spec if k != "chord")

    def shape(self):
        return self.shapeCombo.currentData()

    def thicknessChanges(self):
        return [(p, s.value()) for p, s, old in zip(self.wing.WingPanels, self.thicknessSpins, self.initialThickness) if abs(s.value() - old) > 1e-9]

    def ribChanges(self):
        return [(p, s.value()) for p, s, old in zip(self.wing.WingPanels, self.ribSpins, self.initialRibs) if s.value() != old]

    # ------------------------------------------------------------------ actions
    def applyNow(self):
        """Make the changes of the tabs that were touched. A wrong profile is refused
        before anything is changed. Returns True if everything was applied."""
        doc = self.wing.Document
        problem = self.profile.error() if self.profileChanged() else None
        if problem:
            self.tabs.setCurrentIndex(0)
            QtWidgets.QMessageBox.warning(self, translate("WingEditor", "Wing editor"), problem)
            return False
        try:
            if self.shape() != KEEP:
                doc.openTransaction(translate("WingEditor", "Wing planform"))
                try:
                    PF.applyPlanform(self.wing, self.shape())
                except Exception:
                    doc.abortTransaction()
                    raise
                doc.commitTransaction()
                self.shapeCombo.setCurrentIndex(0)
            changes = self.ribChanges()
            if changes:
                doc.openTransaction(translate("WingEditor", "Ribs per panel"))
                try:
                    for panel, count in changes:
                        panel.IntermediateRibs = count
                    doc.recompute()
                except Exception:
                    doc.abortTransaction()
                    raise
                doc.commitTransaction()
                self.initialRibs = [s.value() for s in self.ribSpins]
            thickness = self.thicknessChanges()
            if thickness:
                doc.openTransaction(translate("WingEditor", "Rib thickness per panel"))
                try:
                    for panel, value in thickness:
                        panel.RibThickness = value  # its ribs follow, and keep it when they are rebuilt
                    doc.recompute()
                except Exception:
                    doc.abortTransaction()
                    raise
                doc.commitTransaction()
                self.initialThickness = [s.value() for s in self.thicknessSpins]
            if self.profileChanged():
                RP.apply(self.root, self.profile.spec(), "wing", chord=False)
                self.initialSpec = RP.specOfRib(self.root)
        except (ValueError, PF.PlanformError) as exc:
            QtWidgets.QMessageBox.warning(self, translate("WingEditor", "Wing editor"), str(exc))
            return False
        except Exception as exc:  # not a wrong setting: say so, never leave the dialog silent
            import traceback

            FreeCAD.Console.PrintError("Wing editor: %s\n%s\n" % (exc, traceback.format_exc()))
            QtWidgets.QMessageBox.critical(self, translate("WingEditor", "Wing editor"), translate("WingEditor", "The changes could not be applied: %s (details in the report view)") % exc)
            return False
        FreeCAD.Console.PrintMessage("Wing editor: changes applied to %s\n" % self.wing.Label)
        self.refreshSummary()
        return True

    def _ok(self):
        if self.applyNow():
            self.accept()
