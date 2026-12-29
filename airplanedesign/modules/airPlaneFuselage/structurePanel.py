"""The formers of a fuselage in a table: move, add, remove; the motor former, the stringers and the DXF files. Each change is one undo step."""

__title__ = "AirPlaneDesign - fuselage structure panel"

import FreeCAD
from PySide import QtCore, QtWidgets

from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate

from . import fuselageStructure as FS

FIELDS = (("motor", QT_TRANSLATE_NOOP("Fuselage", "Motor former, from the nose")), ("motor_thickness", QT_TRANSLATE_NOOP("Fuselage", "Motor former thickness")),
          ("stringers", QT_TRANSLATE_NOOP("Fuselage", "Stringers")), ("stringer_size", QT_TRANSLATE_NOOP("Fuselage", "Stringer side")),
          ("cut_width", QT_TRANSLATE_NOOP("Fuselage", "Width of the cut")))


class StructurePanel(QtWidgets.QWidget):
    def __init__(self, obj, parent=None):
        super().__init__(parent)
        self.obj = obj
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.fields = {}
        for key, text in FIELDS:
            edit = QtWidgets.QLineEdit()
            edit.editingFinished.connect(lambda k=key: self._onField(k))
            self.fields[key] = edit
            form.addRow(translate("Fuselage", text), edit)
        layout.addLayout(form)
        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([translate("Fuselage", "From nose"), translate("Fuselage", "Thickness")])
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.itemChanged.connect(self._onItem)
        layout.addWidget(self.table, 1)
        buttons = QtWidgets.QHBoxLayout()
        self.buttons = {}
        for key, text, action in (("add", QT_TRANSLATE_NOOP("Fuselage", "Add a former"), self.addFormer),
                                  ("remove", QT_TRANSLATE_NOOP("Fuselage", "Remove"), self.removeFormer),
                                  ("export", QT_TRANSLATE_NOOP("Fuselage", "Write the DXF files"), self.export)):
            button = QtWidgets.QPushButton(translate("Fuselage", text))
            button.setAutoDefault(False)
            button.clicked.connect(lambda _c=False, run=action: run())
            self.buttons[key] = button
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.message = QtWidgets.QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.load()

    def load(self):
        values = FS.settingsOf(self.obj)
        row = self.table.currentRow()
        for key, edit in self.fields.items():
            edit.setText("%g" % values[key])
        self.table.blockSignals(True)
        self.table.setRowCount(len(values["formers"]))
        for r, former in enumerate(values["formers"]):
            for c in range(2):
                self.table.setItem(r, c, QtWidgets.QTableWidgetItem("%g" % round(former[c], 2)))
        if 0 <= row < len(values["formers"]):
            self.table.setCurrentCell(row, 0)
        self.table.blockSignals(False)

    def apply(self, **changes):
        try:
            FS.setStructure(self.obj, **changes)
            self.message.setText("")
        except ValueError as exc:
            self.message.setText(str(exc))
        QtCore.QTimer.singleShot(0, self.load)

    def _number(self, text):
        try:
            return float(text.replace(",", "."))
        except ValueError:
            self.message.setText(translate("Fuselage", "'%s' is not a number") % text)
            QtCore.QTimer.singleShot(0, self.load)
            return None

    def _onField(self, key):
        value = self._number(self.fields[key].text())
        if value is not None and abs(value - FS.settingsOf(self.obj)[key]) > 1e-9:
            self.apply(**{key: int(value) if key == "stringers" else value})

    def _onItem(self, item):
        value = self._number(item.text())
        if value is not None:
            formers = FS.settingsOf(self.obj)["formers"]
            formers[item.row()][item.column()] = value
            self.apply(formers=formers)

    def addFormer(self):
        """A former half way between the selected one (the motor former when none is selected) and the next."""
        values = FS.settingsOf(self.obj)
        formers = values["formers"]
        i = self.table.currentRow()
        before = formers[i] if i >= 0 else [values["motor"], values["motor_thickness"]]
        following = formers[i + 1] if i + 1 < len(formers) else None
        if following is None and i >= 0:  # after the last one: between the previous and it
            before, following = (formers[i - 1] if i else [values["motor"], values["motor_thickness"]]), formers[i]
        x = (before[0] + before[1] + following[0]) / 2.0
        self.apply(formers=formers + [[round(x, 1), FS.FORMER_THICKNESS]])

    def removeFormer(self):
        i = self.table.currentRow()
        if i < 0:
            self.message.setText(translate("Fuselage", "Select a former first."))
            return
        formers = FS.settingsOf(self.obj)["formers"]
        del formers[i]
        self.apply(formers=formers)

    def export(self):
        folder = None
        if not (self.obj.ExportFolder or self.obj.Document.FileName):
            folder = QtWidgets.QFileDialog.getExistingDirectory(self, translate("Fuselage", "Write the DXF files"))
            if not folder:
                return
        try:
            paths = FS.exportStructure(self.obj, folder)
            self.message.setText("\n".join(paths))
        except ValueError as exc:
            self.message.setText(str(exc))


_window = {"dialog": None}


def show(obj, parent=None):
    """The panel in a window of its own, not modal; one at a time."""
    old = _window["dialog"]
    if old is not None:
        try:
            old.close()
        except RuntimeError:  # already deleted by Qt
            pass
    if parent is None and FreeCAD.GuiUp:
        import FreeCADGui

        parent = FreeCADGui.getMainWindow()
    dialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle(translate("Fuselage", "Fuselage structure") + " - " + obj.Label)
    dialog.setWindowModality(QtCore.Qt.NonModal)
    layout = QtWidgets.QVBoxLayout(dialog)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(StructurePanel(obj))
    close = QtWidgets.QPushButton(translate("Fuselage", "Close"))
    close.setAutoDefault(False)
    close.clicked.connect(dialog.close)
    layout.addWidget(close)
    dialog.resize(460, 560)
    dialog.show()
    _window["dialog"] = dialog
    return dialog
