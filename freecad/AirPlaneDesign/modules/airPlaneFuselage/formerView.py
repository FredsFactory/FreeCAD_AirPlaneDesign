"""The 2D view of a former, seen from the nose, as the ribs have theirs: what would be cut, with its openings and notches, and the doubler
glued behind it."""

__title__ = "AirPlaneDesign - 2D view of a former"

from PySide import QtCore, QtGui, QtWidgets

from freecad.AirPlaneDesign.i18n import translate

WOOD, DOUBLER, LINE = (210, 168, 110), (150, 100, 60, 170), (40, 30, 20)


def outlinesOf(shape):
    """``[(behind, [wires])]`` of the front faces of the parts of a former, each wire as points (y, z): the former first, then what is behind."""
    parts = []
    for solid in sorted(shape.Solids, key=lambda s: s.BoundBox.XMin):
        across = [f for f in solid.Faces if f.BoundBox.XLength < 0.05]  # the faces across the fuselage: front and back
        front = min((f.BoundBox.XMin for f in across), default=0.0)
        for face in across:
            if face.BoundBox.XMin - front < 0.05:  # the bounding box of a solid is wider than its faces by the tolerances
                wires = [[(p.y, p.z) for p in wire.discretize(120)] for wire in face.Wires]
                parts.append((front, wires))
    first = min((x for x, _w in parts), default=0.0)
    return [(x > first + 1e-3, wires) for x, wires in parts]


class FormerView(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("former_view")
        self.parts = []
        self.setMinimumHeight(200)
        self.setToolTip(translate("Fuselage", "The former seen from the nose; darker: the doubler glued behind it"))

    def setShape(self, shape):
        self.parts = [] if shape is None or shape.isNull() else outlinesOf(shape)
        self.update()

    def paintEvent(self, _event):
        points = [p for _behind, wires in self.parts for wire in wires for p in wire]
        if not points:
            return
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        ys, zs = [p[0] for p in points], [p[1] for p in points]
        wide, high = max(max(ys) - min(ys), 1e-6), max(max(zs) - min(zs), 1e-6)
        scale = min((self.width() - 12) / wide, (self.height() - 30) / high)
        cy, cz = (max(ys) + min(ys)) / 2.0, (max(zs) + min(zs)) / 2.0
        middle = QtCore.QPointF(self.width() / 2.0, (self.height() - 18) / 2.0)
        for behind, wires in self.parts:
            path = QtGui.QPainterPath()
            path.setFillRule(QtCore.Qt.OddEvenFill)
            for wire in wires:
                # seen from the nose: +y of the model is on the left
                corners = [middle + QtCore.QPointF((cy - y) * scale, (cz - z) * scale) for y, z in wire]
                path.addPolygon(QtGui.QPolygonF(corners + corners[:1]))
            painter.setPen(QtGui.QPen(QtGui.QColor(*LINE), 1.0))
            painter.setBrush(QtGui.QBrush(QtGui.QColor(*(DOUBLER if behind else WOOD))))
            painter.drawPath(path)
        painter.setPen(self.palette().color(QtGui.QPalette.WindowText))
        painter.drawText(self.rect(), QtCore.Qt.AlignHCenter | QtCore.Qt.AlignBottom, "%.0f x %.0f mm" % (wide, high))
        painter.end()
