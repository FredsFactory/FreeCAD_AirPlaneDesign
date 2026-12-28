"""The *Manufacturing* tab of the Wing panel (roadmap 8.6.4): the method of the surface shown, its settings and the export folder.
Showing it writes nothing in the document."""

__title__ = "AirPlaneDesign - manufacturing tab"

from PySide import QtCore, QtWidgets

from airplanedesign.i18n import translate
from airplanedesign.propertyform import PropertyForm

from . import manufacturing as MF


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
        self.form = PropertyForm(context="ManufacturingFields", onChange=self.refresh)
        outer.addWidget(self.form)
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
        note = QtWidgets.QLabel(translate("Manufacturing", "These settings are kept with the surface. The parts and their files come with the next steps: nothing is made yet."))
        note.setWordWrap(True)
        outer.addWidget(note)
        outer.addStretch(1)
        self.refresh()

    def refresh(self):
        chosen = MF.method(self.wing)
        self.method.setCurrentIndex(self.method.findData(chosen))
        specs = [(name, label) for name, _default, label, _tip in MF.SETTINGS.get(chosen, ())]
        if specs and self.form.obj is self.wing and list(getattr(self.form, "widgets", {})) == [s[0] for s in specs]:
            self.form.load()  # same fields: keep them (this may run inside one of their own signals)
        else:
            self.form.setObject(self.wing, specs)
        self.form.setVisible(bool(specs))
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

    def _onFolder(self):
        MF.setExportFolder(self.wing, self.folder.text())
        self.refresh()

    def _onBrowse(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, translate("Manufacturing", "Export folder"), self.folder.text())
        if folder:
            MF.setExportFolder(self.wing, folder)
            self.folder.setText(folder)
            self.refresh()
