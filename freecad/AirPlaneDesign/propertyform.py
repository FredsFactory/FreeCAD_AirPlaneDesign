"""A form that edits the properties of a FreeCAD object, one field per property.

Used by the structure dialog (comb, spar, wing key, cut-out) and by the wing editor, so
that every object is edited the same way: the field type comes from the property type
(length / float -> number box, integer, boolean -> check box, enumeration -> list, list of
numbers -> comma separated text), the tooltip from the property's documentation, and every
change is one undo step followed by a recompute.

Only ``PySide`` and ``FreeCAD`` are needed: the form can be tested without the GUI
workbench loaded."""

__title__ = "FreeCAD airPlaneDesign - property form"

from PySide import QtWidgets

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

# Every enumeration value a structure element can hold. The value is what a document stores and never
# changes; the forms show its translation. Listed here so that the extractor finds them.
VALUES = (
    QT_TRANSLATE_NOOP("PropertyValue", "aileron"),
    QT_TRANSLATE_NOOP("PropertyValue", "flap"),
    QT_TRANSLATE_NOOP("PropertyValue", "elevator"),
    QT_TRANSLATE_NOOP("PropertyValue", "rudder"),
    QT_TRANSLATE_NOOP("PropertyValue", "none"),
    QT_TRANSLATE_NOOP("PropertyValue", "traditional"),
    QT_TRANSLATE_NOOP("PropertyValue", "print3d"),
    QT_TRANSLATE_NOOP("PropertyValue", "hotwire"),
    QT_TRANSLATE_NOOP("PropertyValue", "strip"),
    QT_TRANSLATE_NOOP("PropertyValue", "tube"),
    QT_TRANSLATE_NOOP("PropertyValue", "top"),
    QT_TRANSLATE_NOOP("PropertyValue", "bottom"),
    QT_TRANSLATE_NOOP("PropertyValue", "front"),
    QT_TRANSLATE_NOOP("PropertyValue", "rear"),
    QT_TRANSLATE_NOOP("PropertyValue", "none"),
    QT_TRANSLATE_NOOP("PropertyValue", "meanline"),
    QT_TRANSLATE_NOOP("PropertyValue", "free"),
    QT_TRANSLATE_NOOP("PropertyValue", "contour"),
    QT_TRANSLATE_NOOP("PropertyValue", "upper_surface"),
    QT_TRANSLATE_NOOP("PropertyValue", "lower_surface"),
    QT_TRANSLATE_NOOP("PropertyValue", "perpendicular"),
    QT_TRANSLATE_NOOP("PropertyValue", "leading_edge"),
    QT_TRANSLATE_NOOP("PropertyValue", "trailing_edge"),
    QT_TRANSLATE_NOOP("PropertyValue", "chord"),
    QT_TRANSLATE_NOOP("PropertyValue", "circle"),
    QT_TRANSLATE_NOOP("PropertyValue", "oblong"),
    QT_TRANSLATE_NOOP("PropertyValue", "rounded"),
    QT_TRANSLATE_NOOP("PropertyValue", "rectangle"),
    QT_TRANSLATE_NOOP("PropertyValue", "profile"),
)

LENGTHS = ("App::PropertyLength", "App::PropertyDistance")
FLOATS = ("App::PropertyFloat", "App::PropertyFloatConstraint", "App::PropertyQuantity")
ROW_HEIGHT = 26  # px: a field must not be squeezed when the form sits in a scroll area
INTEGERS = ("App::PropertyInteger", "App::PropertyIntegerConstraint", "App::PropertyQuantityConstraint")


def parseNumbers(text):
    """``"250, 500;750"`` -> ``[250.0, 500.0, 750.0]``, sorted. ``ValueError`` if a token is not a number."""
    tokens = [t for t in text.replace(";", ",").replace(" ", ",").split(",") if t.strip()]
    return sorted(float(t) for t in tokens)


def parseVectors(text):
    """``"40 0 60; 90 -10 35"`` -> ``[(40.0, 0.0, 60.0), (90.0, -10.0, 35.0)]``. ``ValueError`` if a group is not three numbers."""
    out = []
    for group in text.split(";"):
        values = [float(t) for t in group.replace(",", " ").split()]
        if values:
            if len(values) != 3:
                raise ValueError(translate("PropertyForm", "three numbers in each group, the groups separated by ;"))
            out.append(tuple(values))
    return out


class PropertyForm(QtWidgets.QWidget):
    """Fields for ``specs`` = ``[(property, label), ...]`` (or ``(property, label, tooltip)``)
    of ``obj``. ``onChange()`` is called after each applied change."""

    def __init__(self, obj=None, specs=(), onChange=None, parent=None, context="PropertyForm"):
        super().__init__(parent)
        self.context = context  # the translation context of the labels of ``specs`` (marked with QT_TRANSLATE_NOOP)
        self.onChange = onChange
        self.obj = None
        self.widgets = {}
        self.form = QtWidgets.QFormLayout(self)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setVerticalSpacing(6)
        if obj is not None:
            self.setObject(obj, specs)

    # ------------------------------------------------------------ building
    def setObject(self, obj, specs):
        """Show the properties of ``obj`` listed in ``specs`` (those it does not have are skipped)."""
        while self.form.rowCount():
            self.form.removeRow(0)
        self.widgets = {}
        self.obj = obj
        for spec in specs:
            prop, label = spec[0], spec[1]
            if prop not in obj.PropertiesList:
                continue
            widget = self._makeWidget(prop)
            if widget is None:
                continue
            widget.setMinimumHeight(ROW_HEIGHT)
            widget.setToolTip(spec[2] if len(spec) > 2 else obj.getDocumentationOfProperty(prop))
            self.widgets[prop] = widget
            label = translate(self.context, label)
            if isinstance(widget, QtWidgets.QCheckBox):
                widget.setText(label)
                self.form.addRow(widget)
            else:
                self.form.addRow(label, widget)
        # keep every row at its natural height inside a scroll area (it would squeeze them)
        self.setMinimumHeight(len(self.widgets) * (ROW_HEIGHT + self.form.verticalSpacing()))
        self.load()

    def _makeWidget(self, prop):
        kind = self.obj.getTypeIdOfProperty(prop)
        if kind in LENGTHS or kind in FLOATS:
            box = QtWidgets.QDoubleSpinBox()
            box.setDecimals(3)
            box.setRange(0.0 if kind == "App::PropertyLength" else -1e6, 1e6)
            if kind in LENGTHS:
                box.setSuffix(" mm")
            box.editingFinished.connect(lambda p=prop, b=box: self.commit(p, b.value()))
            return box
        if kind in INTEGERS:
            box = QtWidgets.QSpinBox()
            box.setRange(-1000000, 1000000)
            box.editingFinished.connect(lambda p=prop, b=box: self.commit(p, b.value()))
            return box
        if kind == "App::PropertyBool":
            box = QtWidgets.QCheckBox()
            box.toggled.connect(lambda on, p=prop: self.commit(p, bool(on)))
            return box
        if kind == "App::PropertyEnumeration":
            combo = QtWidgets.QComboBox()
            for value in self.obj.getEnumerationsOfProperty(prop):
                combo.addItem(translate("PropertyValue", value), value)  # shown translated, stored as it is
            combo.activated.connect(lambda _i, p=prop, c=combo: self.commit(p, c.currentData()))
            return combo
        if kind == "App::PropertyFloatList":
            edit = QtWidgets.QLineEdit()
            edit.setPlaceholderText(translate("PropertyForm", "numbers separated by commas"))
            edit.editingFinished.connect(lambda p=prop, e=edit: self._commitList(p, e))
            return edit
        if kind == "App::PropertyVectorList":
            edit = QtWidgets.QLineEdit()
            edit.setPlaceholderText(translate("PropertyForm", "distance front rear; distance front rear"))
            edit.editingFinished.connect(lambda p=prop, e=edit: self._commitVectors(p, e))
            return edit
        return None

    # ------------------------------------------------------------ values
    def load(self):
        """Fill the fields from the object (without applying anything)."""
        if self.obj is None:
            return
        for prop, widget in self.widgets.items():
            widget.blockSignals(True)
            value = getattr(self.obj, prop)
            if isinstance(widget, QtWidgets.QDoubleSpinBox):
                widget.setValue(float(getattr(value, "Value", value)))
            elif isinstance(widget, QtWidgets.QSpinBox):
                widget.setValue(int(getattr(value, "Value", value)))
            elif isinstance(widget, QtWidgets.QCheckBox):
                widget.setChecked(bool(value))
            elif isinstance(widget, QtWidgets.QComboBox):
                widget.setCurrentIndex(max(0, widget.findData(str(value))))
            elif isinstance(widget, QtWidgets.QLineEdit) and self.obj.getTypeIdOfProperty(prop) == "App::PropertyVectorList":
                widget.setText("; ".join("%g %g %g" % (v.x, v.y, v.z) for v in value))
            elif isinstance(widget, QtWidgets.QLineEdit):
                widget.setText(", ".join("%g" % v for v in value))
            widget.blockSignals(False)

    def _commitList(self, prop, edit):
        try:
            values = parseNumbers(edit.text())
        except ValueError:
            QtWidgets.QMessageBox.warning(self, translate("PropertyForm", "Edit"), translate("PropertyForm", "%s: numbers separated by commas, for instance 250, 500.") % prop)
            self.load()
            return
        self.commit(prop, values)

    def _commitVectors(self, prop, edit):
        try:
            values = parseVectors(edit.text())
            check = getattr(getattr(self.obj, "Proxy", None), "checkValue", None)
            if check is not None:
                check(self.obj, prop, values)
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, translate("PropertyForm", "Edit"), "%s: %s" % (prop, exc))
            self.load()
            return
        import FreeCAD

        self.commit(prop, [FreeCAD.Vector(*v) for v in values])

    def commit(self, prop, value):
        """Write ``value`` to the property: one undo step, then recompute. A value the object
        refuses is reported and the old one is put back."""
        obj = self.obj
        if obj is None:
            return
        current = getattr(obj, prop)
        current = getattr(current, "Value", current)
        if isinstance(value, float) and isinstance(current, (int, float)):
            if abs(current - value) < 1e-9:
                return
        elif current == value:
            return
        doc = obj.Document
        doc.openTransaction("Edit %s %s" % (obj.Label, prop))
        try:
            setattr(obj, prop, value)
            doc.commitTransaction()
            doc.recompute()
        except Exception as exc:  # a value the property refuses: back to the old one
            doc.abortTransaction()
            QtWidgets.QMessageBox.warning(self, translate("PropertyForm", "Edit"), "%s: %s" % (prop, exc))
        self.load()
        if self.onChange is not None:
            self.onChange()
