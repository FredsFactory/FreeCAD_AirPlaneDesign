"""The wizard that cuts a three-view sheet (roadmap 8.3.6): *Air Plane Design > Plans > Cut a three-view sheet...*

The sheet is shown whole. For each view (top, nose-on, profile) the user draws a rectangle around it with the mouse (or clicks a rectangle the program
proposed, dashed grey), picks the rotation that puts it the right way (the nose to the left) and CHECKS the preview next to it: the plans are added only when
at least one view is cut and the user has said the previews are right. The cut views become the plans of the selected aircraft, in one undo step.

The rotation is free: a quarter turn for a view drawn sideways, a fraction of a degree for a crooked scan (the corners that appear are white). The sheet and
the cuts stay in the aircraft, so *Edit the three-view cut...* reopens the wizard on them, to correct a rectangle or an angle; the plans are then cut again
(a plan that was calibrated has to be calibrated again).
"""

__title__ = "AirPlaneDesign - three-view sheet wizard"

import FreeCAD

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

try:
    import FreeCADGui
except ImportError:  # pragma: no cover - no interface
    FreeCADGui = None

from freecad.AirPlaneDesign.modules.airPlaneAircraft import wizardHelp as WH

from . import planImages as PI
from . import sheetCut as SC

VIEWS = (  # name, label, what the preview must look like
    ("top", QT_TRANSLATE_NOOP("SheetWizard", "Top view"), QT_TRANSLATE_NOOP("SheetWizard", "from above, the nose to the left, the wing tips up and down")),
    ("nose", QT_TRANSLATE_NOOP("SheetWizard", "Nose-on view"), QT_TRANSLATE_NOOP("SheetWizard", "seen from the front (from the nose), the right wing of the aircraft on the left of the drawing, up is up")),
    ("profile", QT_TRANSLATE_NOOP("SheetWizard", "Profile"), QT_TRANSLATE_NOOP("SheetWizard", "from the side, the nose to the left, up is up")),
)
COLOURS = {"top": (220, 40, 40), "nose": (30, 150, 60), "profile": (40, 70, 220)}
PREVIEW = (240, 130)  # size of a preview, pixels
DRAG_PIXELS = 6  # a press and a release closer than this (on the screen) are a click
HANDLE_PIXELS = 8  # how near an edge or a corner of a rectangle the mouse must be to take it (on the screen)
MIN_BOX = 20  # the smallest rectangle, in pixels of the sheet


def _widgets():
    from PySide import QtCore, QtGui, QtWidgets

    return QtCore, QtGui, QtWidgets


def reshaped_for_test(box, mode, dx, dy, size):
    """``SheetView.reshaped`` without a view (the rule of a drag, for the tests)."""
    return _viewClass().reshaped(box, mode, dx, dy, size)


def _viewClass():
    QtCore, QtGui, QtWidgets = _widgets()

    class SheetView(QtWidgets.QGraphicsView):
        """The sheet, with the rectangle of each view and the proposed ones. With the left button: drag on the empty sheet to draw the rectangle of the chosen view
        (``chosen(box)``); drag an edge or a corner of a rectangle to resize it and its inside to move it (``edited(view, box)`` when released); a click on a proposal
        gives it to the chosen view, a click inside a rectangle chooses its view (``picked(view)``)."""

        def __init__(self, pixmap, chosen, edited, picked, parent=None):
            super().__init__(parent)
            self.chosen, self.edited, self.picked = chosen, edited, picked
            self.scene_ = QtWidgets.QGraphicsScene(self)
            self.setScene(self.scene_)
            self.item = self.scene_.addPixmap(pixmap)
            self.scene_.setSceneRect(self.item.boundingRect())
            self.setRenderHint(QtGui.QPainter.SmoothPixmapTransform)
            self.setMouseTracking(True)
            self.viewport().setMouseTracking(True)
            self.boxes = {}  # view -> rectangle item
            self.coords = {}  # view -> [x0, y0, x1, y1] (sheet pixels)
            self.proposals = []  # (box, item)
            self.hovered = None  # the index of the proposal under the mouse
            self.start = None  # the press: screen position
            self.drag = None  # what the press does: ("draw",) | ("edit", view, mode, original box)
            self.rubber = None
            self.zoomed = False

        def fit(self):
            self.fitInView(self.scene_.sceneRect(), QtCore.Qt.KeepAspectRatio)
            self.zoomed = False

        def resizeEvent(self, event):
            super().resizeEvent(event)
            if not self.zoomed:
                self.fit()

        def wheelEvent(self, event):
            self.zoomed = True
            factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
            self.scale(factor, factor)

        # ------------------------------------------------------------------ the rectangles
        def _place(self, view, box):
            """Put the item of ``view`` on ``box`` (no new item: used while dragging)."""
            item = self.boxes.get(view)
            if item is not None:
                x0, y0, x1, y1 = box
                item.setRect(QtCore.QRectF(x0, y0, x1 - x0, y1 - y0))
                for child in item.childItems():
                    child.setPos(x0 + 6, y0 + 4)

        def setBox(self, view, box):
            item = self.boxes.pop(view, None)
            if item is not None:
                self.scene_.removeItem(item)
            self.coords.pop(view, None)
            if box is None:
                return
            x0, y0, x1, y1 = box
            self.coords[view] = [x0, y0, x1, y1]
            item = self.scene_.addRect(QtCore.QRectF(x0, y0, x1 - x0, y1 - y0), QtGui.QPen(QtGui.QColor(*COLOURS[view]), 0))
            pen = item.pen()
            pen.setCosmetic(True)
            pen.setWidth(3)
            item.setPen(pen)
            label = self.scene_.addSimpleText(dict((n, translate("SheetWizard", t)) for n, t, _h in VIEWS)[view])
            label.setBrush(QtGui.QBrush(QtGui.QColor(*COLOURS[view])))
            label.setParentItem(item)
            label.setPos(x0 + 6, y0 + 4)
            label.setScale(max(1.0, (x1 - x0) / 400.0))
            self.boxes[view] = item

        def setProposals(self, boxes):
            for _box, item in self.proposals:
                self.scene_.removeItem(item)
            self.proposals = []
            self.hovered = None
            sheet = self.scene_.sceneRect()
            for number, box in enumerate(boxes, 1):
                pen = QtGui.QPen(QtGui.QColor(120, 120, 120))
                pen.setStyle(QtCore.Qt.DashLine)
                pen.setCosmetic(True)
                pen.setWidth(2)
                item = self.scene_.addRect(QtCore.QRectF(box[0], box[1], box[2] - box[0], box[3] - box[1]), pen)
                label = self.scene_.addSimpleText(str(number))  # the number says which rectangle the list of a view means
                label.setBrush(QtGui.QBrush(QtGui.QColor(255, 140, 0)))
                label.setParentItem(item)
                label.setPos(box[0] + 12, box[1] + 8)
                label.setScale(max(1.5, sheet.width() / 220.0))
                self.proposals.append((box, item))

        def proposalAt(self, point):
            """The proposal under the sheet point (the smallest), as its index, or None."""
            under = [(i, box) for i, (box, _item) in enumerate(self.proposals) if box[0] <= point.x() <= box[2] and box[1] <= point.y() <= box[3]]
            return min(under, key=lambda t: (t[1][2] - t[1][0]) * (t[1][3] - t[1][1]))[0] if under else None

        def _highlight(self, index):
            """Colour the proposal ``index`` (None: none) so that the user sees what a click would take."""
            if index == self.hovered:
                return
            for i, (_box, item) in enumerate(self.proposals):
                item.setBrush(QtGui.QBrush(QtGui.QColor(255, 160, 0, 60)) if i == index else QtGui.QBrush(QtCore.Qt.NoBrush))
            self.hovered = index

        def _clamped(self, point):
            rect = self.scene_.sceneRect()
            return QtCore.QPointF(min(max(point.x(), rect.left()), rect.right()), min(max(point.y(), rect.top()), rect.bottom()))

        def hit(self, point):
            """What is under the sheet point ``point`` (a ``QPointF``): ``(view, mode)`` with ``mode`` among ``l r t b tl tr bl br`` (an edge or a corner: resize) and
            ``move`` (the inside), or None. An edge or a corner wins over an inside; of several, the nearest edge, or the smallest rectangle."""
            tol = HANDLE_PIXELS / max(self.transform().m11(), 1e-9)
            x, y = point.x(), point.y()
            edges, insides = [], []
            for view, (x0, y0, x1, y1) in self.coords.items():
                if not (x0 - tol <= x <= x1 + tol and y0 - tol <= y <= y1 + tol):
                    continue
                dl, dr, dt, db = abs(x - x0), abs(x - x1), abs(y - y0), abs(y - y1)
                horizontal = "l" if dl <= tol and dl <= dr else "r" if dr <= tol else ""
                vertical = "t" if dt <= tol and dt <= db else "b" if db <= tol else ""
                if horizontal or vertical:
                    distance = min([d for d, on in ((dl, horizontal == "l"), (dr, horizontal == "r"), (dt, vertical == "t"), (db, vertical == "b")) if on])
                    edges.append((distance, view, vertical + horizontal))
                elif x0 <= x <= x1 and y0 <= y <= y1:
                    insides.append(((x1 - x0) * (y1 - y0), view, "move"))
            if edges:
                _d, view, mode = min(edges)
                return view, mode
            if insides:
                _a, view, mode = min(insides)
                return view, mode
            return None

        def _cursor(self, mode):
            shape = {"l": QtCore.Qt.SizeHorCursor, "r": QtCore.Qt.SizeHorCursor, "t": QtCore.Qt.SizeVerCursor, "b": QtCore.Qt.SizeVerCursor,
                     "tl": QtCore.Qt.SizeFDiagCursor, "br": QtCore.Qt.SizeFDiagCursor, "tr": QtCore.Qt.SizeBDiagCursor, "bl": QtCore.Qt.SizeBDiagCursor,
                     "move": QtCore.Qt.SizeAllCursor}.get(mode, QtCore.Qt.CrossCursor)
            self.viewport().setCursor(shape)

        @staticmethod
        def reshaped(box, mode, dx, dy, size):
            """``box`` after the mouse moved by ``(dx, dy)`` while dragging ``mode``: kept inside the sheet ``size`` and at least ``MIN_BOX`` wide and high."""
            x0, y0, x1, y1 = box
            width, height = size
            if mode == "move":
                dx = min(max(dx, -x0), width - x1)
                dy = min(max(dy, -y0), height - y1)
                return [x0 + dx, y0 + dy, x1 + dx, y1 + dy]
            if "l" in mode:
                x0 = min(max(x0 + dx, 0), x1 - MIN_BOX)
            if "r" in mode:
                x1 = max(min(x1 + dx, width), x0 + MIN_BOX)
            if "t" in mode:
                y0 = min(max(y0 + dy, 0), y1 - MIN_BOX)
            if "b" in mode:
                y1 = max(min(y1 + dy, height), y0 + MIN_BOX)
            return [x0, y0, x1, y1]

        # ------------------------------------------------------------------ the mouse
        def mousePressEvent(self, event):
            if event.button() != QtCore.Qt.LeftButton:
                super().mousePressEvent(event)
                return
            self.start = event.position()
            self.startScene = self._clamped(self.mapToScene(event.position().toPoint()))
            found = self.hit(self.startScene)
            if found is not None:
                view, mode = found
                self.drag = ("edit", view, mode, list(self.coords[view]))
            else:
                self.drag = ("draw",)
                self.rubber = self.scene_.addRect(QtCore.QRectF(self.startScene, self.startScene), QtGui.QPen(QtGui.QColor(255, 160, 0), 0))
            event.accept()

        def mouseMoveEvent(self, event):
            if self.drag is None:
                point = self.mapToScene(event.position().toPoint())
                found = self.hit(point)
                over = self.proposalAt(point) if (found is None or found[1] == "move") else None  # an edge or a corner of a rectangle is a handle first
                self._highlight(over)
                if found is not None and found[1] != "move":
                    self._cursor(found[1])
                elif over is not None:
                    self.viewport().setCursor(QtCore.Qt.PointingHandCursor)  # a click takes this proposal
                else:
                    self._cursor(found[1] if found else None)
                super().mouseMoveEvent(event)
                return
            now = self._clamped(self.mapToScene(event.position().toPoint()))
            if self.drag[0] == "draw":
                self.rubber.setRect(QtCore.QRectF(self.startScene, now).normalized())
            elif (event.position() - self.start).manhattanLength() > DRAG_PIXELS:
                _kind, view, mode, original = self.drag
                size = (self.scene_.sceneRect().width(), self.scene_.sceneRect().height())
                box = self.reshaped(original, mode, now.x() - self.startScene.x(), now.y() - self.startScene.y(), size)
                self.coords[view] = box
                self._place(view, box)
            event.accept()

        def mouseReleaseEvent(self, event):
            if event.button() != QtCore.Qt.LeftButton or self.drag is None:
                super().mouseReleaseEvent(event)
                return
            drag, self.drag = self.drag, None
            if self.rubber is not None:
                self.scene_.removeItem(self.rubber)
                self.rubber = None
            end = self._clamped(self.mapToScene(event.position().toPoint()))
            dragged = (event.position() - self.start).manhattanLength() > DRAG_PIXELS
            if drag[0] == "draw":
                if dragged:
                    rect = QtCore.QRectF(self.startScene, end).normalized()
                    self.chosen((int(rect.left()), int(rect.top()), int(rect.right()), int(rect.bottom())))
                else:  # a click on the empty sheet: the smallest proposal under it
                    self._click(end)
            else:
                _kind, view, _mode, original = drag
                if dragged:
                    box = self.coords[view]
                    self.coords[view] = list(original)  # the dialog sets the box again (and redraws the item)
                    self.edited(view, tuple(int(round(v)) for v in box))
                else:  # a click on a rectangle: a proposal under it goes to the chosen view, else the click chooses the view of the rectangle
                    self._click(end, view)
            event.accept()

        def _click(self, point, view=None):
            under = [box for box, _item in self.proposals if box[0] <= point.x() <= box[2] and box[1] <= point.y() <= box[3]]
            if under:
                self.chosen(min(under, key=lambda b: (b[2] - b[0]) * (b[3] - b[1])))
            elif view is not None:
                self.picked(view)

    return SheetView


def makeDialog(sheet_path, parent=None, initial=None):
    """The wizard dialog for ``sheet_path`` (``PI.PlanError`` when the sheet cannot be read). ``initial``: ``{view: (box, rotation)}`` the dialog starts
    with (the cuts a sheet was cut with before)."""
    QtCore, QtGui, QtWidgets = _widgets()
    sheet = SC.loadSheet(sheet_path)
    SheetView = _viewClass()

    class SheetWizard(QtWidgets.QDialog):
        def __init__(self):
            super().__init__(parent)
            self.setWindowTitle(translate("SheetWizard", "Cut a three-view sheet"))
            self.resize(1100, 760)
            self.sheet, self.path = sheet, sheet_path
            self.boxes = {}  # view -> (x0, y0, x1, y1)
            self.current = "top"
            outer = QtWidgets.QVBoxLayout(self)
            self.help = QtWidgets.QLabel()
            self.help.setWordWrap(True)
            outer.addWidget(self.help)
            body = QtWidgets.QHBoxLayout()
            outer.addLayout(body, 1)
            self.view = SheetView(QtGui.QPixmap.fromImage(sheet), self.draw, self.edit, self.pick)
            body.addWidget(self.view, 3)
            side = QtWidgets.QVBoxLayout()
            body.addLayout(side, 1)
            self.radios, self.rotations, self.previews, self.clears, self.proposalCombos = {}, {}, {}, {}, {}
            self.mirrors = {}  # (view, "h" or "v") -> check box
            self.proposed = []
            group = QtWidgets.QButtonGroup(self)
            for name, label, hint in VIEWS:
                box = QtWidgets.QGroupBox()
                column = QtWidgets.QVBoxLayout(box)
                radio = QtWidgets.QRadioButton(translate("SheetWizard", label))
                radio.setToolTip(translate("SheetWizard", "Draw the rectangle of this view on the sheet"))
                radio.toggled.connect(lambda on, n=name: on and self.select(n))
                group.addButton(radio)
                self.radios[name] = radio
                column.addWidget(radio)
                note = QtWidgets.QLabel(translate("SheetWizard", hint))
                note.setWordWrap(True)
                column.addWidget(note)
                row = QtWidgets.QHBoxLayout()
                row.addWidget(QtWidgets.QLabel(translate("SheetWizard", "Rotation")))
                spin = QtWidgets.QDoubleSpinBox()
                spin.setRange(-SC.MAX_ROTATION, SC.MAX_ROTATION)
                spin.setDecimals(1)
                spin.setSingleStep(0.5)
                spin.setSuffix("°")
                spin.setToolTip(translate("SheetWizard", "Turn the view clockwise, by any angle: a quarter turn until it is the right way up (the nose to the left), then a fraction of a degree to straighten a crooked scan"))
                spin.valueChanged.connect(lambda _v, n=name: self.refresh(n))
                self.rotations[name] = spin
                row.addWidget(spin)
                for step in (-90, 90):
                    quarter = QtWidgets.QPushButton("%+d°" % step)
                    quarter.setFixedWidth(46)
                    quarter.setToolTip(translate("SheetWizard", "A quarter turn"))
                    quarter.clicked.connect(lambda _c=False, n=name, s=step: self.setRotation(n, (self.rotation(n) + s + 180) % 360 - 180))
                    row.addWidget(quarter)
                flip = QtWidgets.QHBoxLayout()
                for code, text, tip in (("h", translate("SheetWizard", "Mirror left-right"), translate("SheetWizard", "Flip the view left to right (a view drawn the other way round: the nose to the right becomes the nose to the left). Done before the rotation")),
                                        ("v", translate("SheetWizard", "Mirror top-bottom"), translate("SheetWizard", "Flip the view top to bottom (a view drawn upside down). Done before the rotation"))):
                    check = QtWidgets.QCheckBox(text)
                    check.setToolTip(tip)
                    check.toggled.connect(lambda _on, n=name: self.refresh(n))
                    self.mirrors[(name, code)] = check
                    flip.addWidget(check)
                column.addLayout(flip)
                proposal = QtWidgets.QComboBox()
                proposal.setToolTip(translate("SheetWizard", "Give this view one of the rectangles the program proposed (they are numbered on the sheet): click Suggest rectangles first"))
                proposal.addItem(translate("SheetWizard", "proposed rectangle: none"))
                proposal.setEnabled(False)
                proposal.activated.connect(lambda index, n=name: self.useProposal(n, index))
                self.proposalCombos[name] = proposal
                column.addWidget(proposal)
                clear = QtWidgets.QPushButton(translate("SheetWizard", "Clear"))
                clear.clicked.connect(lambda _c=False, n=name: self.clear(n))
                self.clears[name] = clear
                row.addWidget(clear)
                column.addLayout(row)
                preview = QtWidgets.QLabel()
                preview.setFixedSize(*PREVIEW)
                preview.setAlignment(QtCore.Qt.AlignCenter)
                preview.setStyleSheet("background: #444; color: #ccc;")
                self.previews[name] = preview
                column.addWidget(preview)
                side.addWidget(box)
            self.suggestButton = QtWidgets.QPushButton(translate("SheetWizard", "Suggest rectangles"))
            self.suggestButton.setToolTip(translate("SheetWizard", "Draw in dashed grey the blocks of the drawing the program found; click one to give it to the chosen view. Views that touch make one block: draw those yourself"))
            self.suggestButton.clicked.connect(self.suggest)
            side.addWidget(self.suggestButton)
            side.addStretch(1)
            self.checked = QtWidgets.QCheckBox(translate("SheetWizard", "I checked the previews: each view is whole and the right way up"))
            outer.addWidget(self.checked)
            self.buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
            self.ok = self.buttons.button(QtWidgets.QDialogButtonBox.Ok)
            self.ok.setText(translate("SheetWizard", "Add the plans"))
            self.guides = []
            self.helpButton = self.buttons.addButton(QtWidgets.QDialogButtonBox.Help)
            self.helpButton.clicked.connect(self.showHelp)
            self.buttons.accepted.connect(self.accept)
            self.buttons.rejected.connect(self.reject)
            outer.addWidget(self.buttons)
            self.checked.toggled.connect(self.update)
            self.radios["top"].setChecked(True)
            self.update()
            for view, cut in (initial or {}).items():
                box, rotation, mirror = SC.splitCut(cut)
                self.setRotation(view, rotation if rotation <= 180 else rotation - 360)
                self.setMirror(view, mirror)
                self.setBox(view, box)
            self.checked.setChecked(False)  # whatever it starts with, the user looks at the previews

        # ------------------------------------------------------------------ the rectangles
        def select(self, name):
            self.current = name
            text = translate("SheetWizard", "Chosen view: %s. Draw its rectangle on the sheet (drag on the empty sheet; the wheel zooms), or click a dashed rectangle. Drag an edge or a corner of a rectangle to resize it, its inside to move it. Then turn it until the preview is the right way up.") % translate("SheetWizard", dict((n, l) for n, l, _h in VIEWS)[name])
            if getattr(self, "proposed", None):
                text += " " + translate("SheetWizard", "%d rectangles are proposed and numbered on the sheet: you can also choose one in the list of the view.") % len(self.proposed)
            self.help.setText(text)

        def draw(self, box):
            """A rectangle was drawn (or a proposal clicked) for the chosen view."""
            self.setBox(self.current, box)
            nxt = next((n for n, _l, _h in VIEWS if n not in self.boxes), None)
            if nxt:
                self.radios[nxt].setChecked(True)

        def edit(self, view, box):
            """A rectangle was resized or moved with the mouse."""
            self.radios[view].setChecked(True)
            self.setBox(view, box)

        def pick(self, view):
            """A click inside the rectangle of ``view``: it becomes the chosen view."""
            self.radios[view].setChecked(True)

        def setBox(self, view, box):
            try:
                box = SC.checkBox(box, (self.sheet.width(), self.sheet.height()))
            except PI.PlanError as exc:
                self.previews[view].setText(str(exc))
                return False
            self.boxes[view] = box
            self.view.setBox(view, box)
            self.checked.setChecked(False)  # a new rectangle has to be looked at again
            self.refresh(view)
            self._syncCombo(view)
            return True

        def clear(self, view):
            self.boxes.pop(view, None)
            self.view.setBox(view, None)
            self.refresh(view)
            self._syncCombo(view)
            self.radios[view].setChecked(True)

        def rotation(self, view):
            return self.rotations[view].value()

        def setRotation(self, view, degrees):
            self.rotations[view].setValue(float(degrees))

        def mirror(self, view):
            """The mirror of ``view``: ``""``, ``"h"``, ``"v"`` or ``"hv"``."""
            return "".join(code for code in "hv" if self.mirrors[(view, code)].isChecked())

        def setMirror(self, view, mirror):
            for code in "hv":
                self.mirrors[(view, code)].setChecked(code in SC.normalMirror(mirror))

        def refresh(self, view):
            """The preview of a view: the crop as it will become the plan."""
            label = self.previews[view]
            if view in self.boxes:
                crop = SC.cropImage(self.sheet, self.boxes[view], self.rotation(view), self.mirror(view))
                label.setPixmap(QtGui.QPixmap.fromImage(crop).scaled(label.size(), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
            else:
                label.setPixmap(QtGui.QPixmap())
                label.setText(translate("SheetWizard", "no rectangle yet"))
            self.checked.setChecked(False)
            self.update()

        def showHelp(self):
            """The Help button: what to do in this dialog, in a window that does not block it."""
            return WH.showGuide(self, translate("SheetWizard", "Help - Cut a three-view sheet"), WH.sheetGuide(), self.guides)

        def suggest(self):
            """Draw the proposals (numbered) on the sheet and in the list of each view."""
            self.view.setProposals(SC.suggestBoxes(self.path))
            self.proposed = [b for b, _i in self.view.proposals]
            for name, combo in self.proposalCombos.items():
                combo.blockSignals(True)
                combo.clear()
                combo.addItem(translate("SheetWizard", "proposed rectangle: none"))
                for number, box in enumerate(self.proposed, 1):
                    combo.addItem(translate("SheetWizard", "rectangle %d (%d x %d)") % (number, box[2] - box[0], box[3] - box[1]))
                combo.setEnabled(bool(self.proposed))
                combo.blockSignals(False)
                self._syncCombo(name)
            self.select(self.current)
            if not self.proposed:
                self.help.setText(translate("SheetWizard", "Nothing found to propose: draw the rectangles on the sheet."))
            return self.proposed

        def useProposal(self, view, index):
            """The user chose proposal ``index`` (1-based; 0 = none) in the list of ``view``."""
            if index <= 0:
                self.clear(view)
                return
            self.setBox(view, self.proposed[index - 1])
            self.radios[view].setChecked(True)

        def _syncCombo(self, view):
            """Show in the list of ``view`` the proposal its rectangle is (none when it was drawn or changed by hand)."""
            combo = self.proposalCombos[view]
            index = 0
            if view in self.boxes and tuple(self.boxes[view]) in [tuple(b) for b in self.proposed]:
                index = [tuple(b) for b in self.proposed].index(tuple(self.boxes[view])) + 1
            combo.blockSignals(True)
            combo.setCurrentIndex(index)
            combo.blockSignals(False)

        def update(self):
            ready = bool(self.boxes) and self.checked.isChecked()
            self.ok.setEnabled(ready)
            self.checked.setEnabled(bool(self.boxes))

        # ------------------------------------------------------------------ result
        def cuts(self):
            """``{view: (box, rotation, mirror)}`` for ``sheetCut.addSheetPlans``."""
            return {view: (box, self.rotation(view), self.mirror(view)) for view, box in self.boxes.items()}

        def showEvent(self, event):
            super().showEvent(event)
            self.view.fit()

    return SheetWizard()


def _apply(main, plane, path, dialog, title):
    """Cut the sheet with what the dialog holds, after warning about the plans it replaces that were calibrated. True when the plans were added."""
    from PySide import QtWidgets

    doc = FreeCAD.ActiveDocument
    cuts = dialog.cuts()
    calibrated = [p.Label for view, p in PI.plans(doc, plane).items() if p.Calibrated and any(SC.VIEW_OF[v] == view for v in cuts)]
    if calibrated:
        answer = QtWidgets.QMessageBox.question(main, title, translate("SheetWizard", "Cutting again replaces the calibrated plan(s) %s: they have to be calibrated again. Continue?") % ", ".join(calibrated))
        if answer != QtWidgets.QMessageBox.Yes:
            return False
    SC.addSheetPlans(doc, plane, path, cuts)
    doc.recompute()
    FreeCAD.Console.PrintMessage(translate("SheetWizard", "%d plan(s) added to %s: calibrate them next (Plans > Calibrate a plan image...)") % (len(cuts), plane.Label) + "\n")
    return True


class CommandCutSheet:
    "Cut a three-view sheet into the plans of the selected aircraft."

    def GetResources(self):
        return {
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignPlanSheet", "Cut a three-view sheet..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignPlanSheet", "Choose the image of a three-view drawing, draw a rectangle around each view, check the previews: the views are "
                                         "added as the plans of the selected aircraft"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from PySide import QtWidgets

        main = FreeCADGui.getMainWindow()
        title = translate("SheetWizard", "Cut a three-view sheet")
        plane = PI.planeOfSelection()
        if plane is None:
            QtWidgets.QMessageBox.information(main, title, translate("SheetWizard", "Select an aircraft (or something of it: a wing, a panel...) in the tree first: the plans are added to its tree."))
            return
        path, _filter = QtWidgets.QFileDialog.getOpenFileName(main, translate("SheetWizard", "Image of the three-view sheet"), "", translate("SheetWizard", "Images (*.png *.jpg *.jpeg *.bmp)"))
        if not path:
            return
        try:
            dialog = makeDialog(path, main)
            if dialog.exec():
                _apply(main, plane, path, dialog, title)
        except PI.PlanError as exc:
            FreeCAD.Console.PrintError("%s\n" % exc)
            QtWidgets.QMessageBox.warning(main, title, str(exc))


class CommandEditSheetCut:
    "Reopen the cut of the sheet of the selected aircraft, to correct a rectangle or an angle."

    def GetResources(self):
        return {
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignPlanSheetEdit", "Edit the three-view cut..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignPlanSheetEdit", "Reopen the wizard on the sheet the plans of the selected aircraft were cut from, with its rectangles "
                                         "and angles: correct them and the plans are cut again (a calibrated plan has to be calibrated again)"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from PySide import QtWidgets

        main = FreeCADGui.getMainWindow()
        title = translate("SheetWizard", "Edit the three-view cut")
        plane = PI.planeOfSelection()
        if plane is None:
            QtWidgets.QMessageBox.information(main, title, translate("SheetWizard", "Select an aircraft (or something of it: a wing, a panel...) in the tree first: the plans are added to its tree."))
            return
        sheet = SC.sheetOf(plane)
        if sheet is None:
            QtWidgets.QMessageBox.information(main, title, translate("SheetWizard", "The plans of %s were not cut from a sheet: use Cut a three-view sheet... first.") % plane.Label)
            return
        try:
            dialog = makeDialog(sheet.ImageFile, main, initial=SC.cutsOf(sheet))
            if dialog.exec():
                _apply(main, plane, sheet.ImageFile, dialog, title)
        except PI.PlanError as exc:
            FreeCAD.Console.PrintError("%s\n" % exc)
            QtWidgets.QMessageBox.warning(main, title, str(exc))


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignPlanSheet", CommandCutSheet())
    register("airPlaneDesignPlanSheetEdit", CommandEditSheetCut())
