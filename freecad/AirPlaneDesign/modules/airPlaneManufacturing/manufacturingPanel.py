"""The *Manufacturing* tab of the Wing panel (roadmap 8.6.4): the method of the surface shown, its settings and the export folder.
Showing it writes nothing in the document."""

__title__ = "AirPlaneDesign - manufacturing tab"

from PySide import QtCore, QtWidgets

from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.propertyform import PropertyForm
from freecad.AirPlaneDesign.undo import undoStep

from . import buildingTabs as BT
from . import exportParts as EX
from . import manufacturing as MF


class SettingsForm(PropertyForm):
    """A form whose change remakes the building tabs in the same undo step (a manufacturing setting recomputes nothing by itself)."""

    def commit(self, prop, value):
        obj = self.obj
        if obj is None:
            return
        current = getattr(obj, prop)
        current = getattr(current, "Value", current)
        if abs(current - value) < 1e-9:
            return
        with undoStep(obj.Document, "Edit %s %s" % (obj.Label, prop)):
            setattr(obj, prop, value)
            tabs = BT.tabsOf(obj)
            if tabs is not None:
                tabs.touch()
                obj.Document.recompute()
        self.load()
        if self.onChange is not None:
            self.onChange()


class ManufacturingPanel(QtWidgets.QWidget):
    def __init__(self, wing, parent=None):
        super().__init__(parent)
        self.wing = wing
        outer = QtWidgets.QVBoxLayout(self)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel(translate("Manufacturing", "Method")))
        self.method = QtWidgets.QComboBox()
        for value in MF.METHODS:
            self.method.addItem(translate("PropertyValue", value), value)
        self.method.activated.connect(self._onMethod)
        row.addWidget(self.method, 1)
        outer.addLayout(row)
        self.form = SettingsForm(context="ManufacturingFields", onChange=self.refresh)
        outer.addWidget(self.form)
        row = QtWidgets.QHBoxLayout()
        self.make = QtWidgets.QPushButton()
        self.make.clicked.connect(self._onMake)
        self.removeTabs = QtWidgets.QPushButton(translate("Manufacturing", "Remove them"))
        self.removeTabs.clicked.connect(self._onRemove)
        row.addWidget(self.make)
        row.addWidget(self.removeTabs)
        outer.addLayout(row)
        outer.addWidget(QtWidgets.QLabel(translate("Manufacturing", "Export folder")))
        row = QtWidgets.QHBoxLayout()
        self.folder = QtWidgets.QLineEdit()
        self.folder.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
        self.folder.editingFinished.connect(self._onFolder)
        self.browse = QtWidgets.QPushButton("...")
        self.browse.clicked.connect(self._onBrowse)
        row.addWidget(self.folder, 1)
        row.addWidget(self.browse)
        outer.addLayout(row)
        self.example = QtWidgets.QLabel()
        self.example.setWordWrap(True)
        self.example.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        outer.addWidget(self.example)
        self.export = QtWidgets.QPushButton(translate("Manufacturing", "Export the files (DXF)"))
        self.export.clicked.connect(self._onExport)
        outer.addWidget(self.export)
        self.exported = QtWidgets.QLabel()
        self.exported.setWordWrap(True)
        self.exported.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        outer.addWidget(self.exported)
        self.note = QtWidgets.QLabel(translate("Manufacturing", "The files of this method are not available yet: its settings are kept with the surface."))
        self.note.setWordWrap(True)
        outer.addWidget(self.note)
        outer.addStretch(1)
        self.refresh()

    def refresh(self):
        chosen = MF.method(self.wing)
        self.method.setCurrentIndex(self.method.findData(chosen))
        specs = [(s[0], s[2]) for s in MF.SETTINGS.get(chosen, ()) if s[0] in self.wing.PropertiesList]
        if specs and self.form.obj is self.wing and list(getattr(self.form, "widgets", {})) == [s[0] for s in specs]:
            self.form.load()  # same fields: keep them (this may run inside one of their own signals)
        else:
            self.form.setObject(self.wing, specs)
        self.form.setVisible(bool(specs))
        made = BT.tabsOf(self.wing) is not None
        self.make.setVisible(chosen == "traditional")
        self.make.setText(translate("Manufacturing", "Remake the building tabs") if made else translate("Manufacturing", "Make the building tabs"))
        self.removeTabs.setVisible(made)
        self.export.setVisible(chosen == "traditional")
        self.note.setVisible(chosen in ("print3d", "hotwire"))
        if not self.folder.hasFocus():
            self.folder.setText(str(getattr(self.wing, "ExportFolder", "")))
        try:
            default = MF.exportFolder(self.wing)
        except ValueError as error:
            default = str(error)
        self.folder.setPlaceholderText(default)
        self.folder.setToolTip(default)
        self.example.setText(translate("Manufacturing", "Part names like: %s") % MF.partName(self.wing, "rib", 3, panel=1))

    def _onMethod(self, _index):
        MF.setMethod(self.wing, self.method.currentData())
        self.refresh()

    def _onMake(self):
        MF.setMethod(self.wing, "traditional")  # settings added since the method was chosen
        try:
            BT.makeTabs(self.wing)
        except ValueError as error:
            QtWidgets.QMessageBox.warning(self, translate("Manufacturing", "Building tabs"), str(error))
        self.refresh()

    def _onRemove(self):
        BT.removeTabs(self.wing)
        self.refresh()

    def _onExport(self):
        MF.setMethod(self.wing, "traditional")  # settings added since the method was chosen
        try:
            written = EX.exportParts(self.wing)
        except ValueError as error:
            self.exported.setText("")
            QtWidgets.QMessageBox.warning(self, translate("Manufacturing", "Export the files (DXF)"), str(error))
            return
        self.exported.setText(translate("Manufacturing", "%d files written in %s") % (len(written), MF.exportFolder(self.wing)))

    def _onFolder(self):
        MF.setExportFolder(self.wing, self.folder.text())
        self.refresh()

    def _onBrowse(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, translate("Manufacturing", "Export folder"), self.folder.text())
        if folder:
            MF.setExportFolder(self.wing, folder)
            self.folder.setText(folder)
            self.refresh()
