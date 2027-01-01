"""The *Quantities* tab of the Wing panel (roadmap 8.6.0): the planform quantities of the whole wing and of each of its
panels. It only reads the document; the numbers come from ``wingQuantities``. Lengths in mm, areas in dm2."""

__title__ = "FreeCAD Airplane Design - wing quantities view"

from PySide import QtCore, QtWidgets

from freecad.AirPlaneDesign.core.surface import SurfaceError
from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.modules.airPlaneWing import wingQuantities as WQ

# (key, label, how the value is written)
TOTALS = (
    ("span", QT_TRANSLATE_NOOP("WingQuantities", "Span"), "%.0f mm"),
    ("area", QT_TRANSLATE_NOOP("WingQuantities", "Area"), "%.2f dm\u00b2"),
    ("aspect_ratio", QT_TRANSLATE_NOOP("WingQuantities", "Aspect ratio"), "%.2f"),
    ("taper", QT_TRANSLATE_NOOP("WingQuantities", "Taper (tip chord / root chord)"), "%.2f"),
    ("mean_chord", QT_TRANSLATE_NOOP("WingQuantities", "Mean chord"), "%.1f mm"),
    ("mac", QT_TRANSLATE_NOOP("WingQuantities", "Mean aerodynamic chord"), "%.1f mm"),
    ("mac_y", QT_TRANSLATE_NOOP("WingQuantities", "Its distance from the root, along the span"), "%.1f mm"),
    ("mac_x", QT_TRANSLATE_NOOP("WingQuantities", "Its leading edge, behind the root one"), "%.1f mm"),
)
COLUMNS = (
    QT_TRANSLATE_NOOP("WingQuantities", "Panel"),
    QT_TRANSLATE_NOOP("WingQuantities", "Span\n(one side)"),
    QT_TRANSLATE_NOOP("WingQuantities", "Area"),
    QT_TRANSLATE_NOOP("WingQuantities", "Share"),
    QT_TRANSLATE_NOOP("WingQuantities", "Taper"),
)


class QuantitiesView(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QtWidgets.QVBoxLayout(self)
        self.message = QtWidgets.QLabel("")
        self.message.setObjectName("wingDockQuantitiesMessage")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        form = QtWidgets.QFormLayout()
        # a value goes under its name when the panel is narrow: the long names must not set the width of the whole panel
        form.setRowWrapPolicy(QtWidgets.QFormLayout.WrapLongRows)
        self.values = {}
        for key, label, _format in TOTALS:
            value = QtWidgets.QLabel("")
            value.setObjectName("wingDockQuantity_" + key)
            value.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            self.values[key] = value
            name = QtWidgets.QLabel(translate("WingQuantities", label))
            name.setWordWrap(True)
            form.addRow(name, value)
        layout.addLayout(form)
        self.table = QtWidgets.QTableWidget(0, len(COLUMNS))
        self.table.setObjectName("wingDockQuantitiesPanels")
        self.table.setHorizontalHeaderLabels([translate("WingQuantities", c) for c in COLUMNS])
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        self.table.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Expanding)
        layout.addWidget(self.table, 1)
        note = QtWidgets.QLabel(translate("WingQuantities", "Planform seen from above: the dihedral does not change it; the areas count both sides of a symmetric wing."))
        note.setWordWrap(True)
        layout.addWidget(note)

    def clear(self, message=""):
        self.message.setText(message)
        for value in self.values.values():
            value.setText("")
        self.table.setRowCount(0)

    def show_wing(self, wing, current=-1):
        """Fill the tab with the quantities of ``wing``, the panel ``current`` (from 0) highlighted; a wing that cannot be
        measured says why."""
        try:
            total = WQ.wingQuantities(wing)
            panels = WQ.panelQuantities(wing)
            root_x = WQ.stationsOf(wing)[0][2]
        except SurfaceError as error:
            self.clear(str(error))
            return
        self.message.setText("")
        shown = dict(total, area=total["area"] / 1e4, mac_x=total["mac_x_le"] - root_x)
        for key, _label, text in TOTALS:
            self.values[key].setText(text % shown[key])
        self.table.setRowCount(len(panels))
        for i, row in enumerate(panels):
            cells = ("%d \u00b7 %s" % (i + 1, row["label"]), "%.0f mm" % row["span"], "%.2f dm\u00b2" % (row["area"] / 1e4),
                     "%.1f %%" % (100.0 * row["share"]), "%.2f" % row["taper"])
            for column, cell in enumerate(cells):
                self.table.setItem(i, column, QtWidgets.QTableWidgetItem(cell))
        self.highlight(current)

    def highlight(self, current):
        if 0 <= current < self.table.rowCount():
            self.table.selectRow(current)
        else:
            self.table.clearSelection()
