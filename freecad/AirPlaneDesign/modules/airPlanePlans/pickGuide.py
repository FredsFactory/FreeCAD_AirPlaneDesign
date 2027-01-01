"""The guide that stays on the screen while points are clicked on the plans (roadmap 0.8.4).

A wizard hides itself while the 3D view is clicked, and a line in the status bar is easy to miss. ``PickGuide`` is a small tool window that floats at the top right of the
main window, takes no focus (the clicks go to the 3D view) and says: which point is being entered (*Point 2 of 6: ...*), the list of all the points with the done ones
ticked, a few words on how to do it, and a Cancel button (Escape does the same in the 3D view).

``setCurrent(index)`` moves to the point ``index`` (0-based; ``len(labels)`` means all done, None that the sequence waits to be resumed); ``close()`` removes it. It holds no state about the clicks: the picker tells it.
"""

__title__ = "AirPlaneDesign - guide while picking points"

from freecad.AirPlaneDesign.i18n import translate

DONE, CURRENT, TODO = "✓", "▶", "•"  # check mark, play, bullet


def progress(labels, index, entered=None):
    """The lines of the list for the point ``index`` being entered: ``[(mark, label)]``. ``entered``: the indexes of the points already entered (default: those before
    ``index``); one of them can be the point being redone, which is then the current one."""
    entered = set(range(index)) if entered is None else entered
    return [(CURRENT if i == index else DONE if i in entered else TODO, label) for i, label in enumerate(labels)]


def headline(labels, index, entered=None):
    """The sentence that names the point being entered. When the point is one that was already entered it says it is entered again."""
    if index is None:
        return translate("PickGuide", "Point taken again. Choose another point in the list, or resume the sequence.")
    if index >= len(labels):
        return translate("PickGuide", "All the points are entered: validate, or click a point to redo it.")
    text = translate("PickGuide", "Point %d of %d: %s") % (index + 1, len(labels), labels[index])
    if entered and index in entered:
        text += " " + translate("PickGuide", "(entered again)")
    return text


class PickGuide:
    """The floating panel. ``labels``: what each point is (one text per click); ``explanation``: a few words on how to do it; ``cancel``: called by the Cancel button."""

    def __init__(self, parent, title, labels, explanation="", cancel=None, select=None, validate=None, resume=None, otherPlan=None, table=None):
        """``table``: ``(read() -> [(x, y) or None], write(index, x, y), highlight(index or None))`` of the coordinates of the points."""
        from PySide import QtCore, QtWidgets

        self.labels, self.index, self.cancel = list(labels), 0, cancel
        self.select, self.validate, self.resume, self.entered = select, validate, resume, set()
        self.window = QtWidgets.QWidget(parent, QtCore.Qt.Tool | QtCore.Qt.WindowStaysOnTopHint)
        self.window.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)  # the clicks keep going to the 3D view
        self.window.setWindowTitle(title)
        self.window.setMinimumWidth(380)
        if parent is not None:  # a tool window has no background of its own: take the one of the theme, or the light text of a dark theme sits on white
            self.window.setPalette(parent.palette())
        self.window.setAutoFillBackground(True)
        layout = QtWidgets.QVBoxLayout(self.window)
        self.titleLabel = QtWidgets.QLabel("<b>%s</b>" % title)
        layout.addWidget(self.titleLabel)
        self.current = QtWidgets.QLabel()
        self.current.setWordWrap(True)
        self.current.setStyleSheet("font-size: 14px; font-weight: bold; color: #ff9d2e;")
        layout.addWidget(self.current)
        self.list = QtWidgets.QListWidget()
        self.list.setFocusPolicy(QtCore.Qt.NoFocus)
        self.list.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        if select is not None:
            self.list.setToolTip(translate("PickGuide", "Click a ticked point to enter it again"))
            self.list.itemClicked.connect(lambda item: self._select(self.list.row(item)))
        self.list.setMaximumHeight(min(220, 24 * max(len(self.labels), 2) + 8))
        layout.addWidget(self.list)
        self.table, self.tableButton, self._table, self._filling = None, None, table, False
        if table is not None:
            self.tableButton = QtWidgets.QPushButton(translate("PickGuide", "Table of the points"))
            self.tableButton.setCheckable(True)
            self.tableButton.setFocusPolicy(QtCore.Qt.NoFocus)
            self.tableButton.setToolTip(translate("PickGuide", "Type or correct the coordinates of each point on its plan (mm)"))
            self.tableButton.toggled.connect(self._showTable)
            layout.addWidget(self.tableButton)
            self.table = QtWidgets.QTableWidget(len(self.labels), 3)
            self.table.setHorizontalHeaderLabels([translate("PickGuide", "Point"), "X (mm)", "Y (mm)"])
            self.table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
            self.table.setMaximumHeight(240)
            self.table.itemChanged.connect(self._onCell)
            self.table.currentCellChanged.connect(lambda row, *_: self._table[2](row if row >= 0 else None))
            self.table.hide()
            layout.addWidget(self.table)
        self.explanationLabel = QtWidgets.QLabel(explanation)
        self.explanationLabel.setWordWrap(True)
        layout.addWidget(self.explanationLabel)
        if select is not None:
            self.redoLabel = QtWidgets.QLabel(translate("PickGuide", "A wrong point? Click it in the list (ticked) and click it again on the plan, or, once all are entered, drag it on the plan. Validate when all the points are entered."))
            self.redoLabel.setWordWrap(True)
            self.redoLabel.setStyleSheet("font-style: italic;")
            layout.addWidget(self.redoLabel)
        self.notice = QtWidgets.QLabel()
        self.notice.setWordWrap(True)
        self.notice.setStyleSheet("color: #ff6b6b; font-weight: bold;")
        self.notice.hide()
        layout.addWidget(self.notice)
        buttons = QtWidgets.QHBoxLayout()
        self.resumeButton = None
        if resume is not None:
            self.resumeButton = QtWidgets.QPushButton(translate("PickGuide", "Resume the sequence"))
            self.resumeButton.setFocusPolicy(QtCore.Qt.NoFocus)
            self.resumeButton.setToolTip(translate("PickGuide", "Go on with the first point not entered yet"))
            self.resumeButton.clicked.connect(self._resume)
            self.resumeButton.hide()
            buttons.addWidget(self.resumeButton)
        self.planButton = None
        if otherPlan is not None:
            self.planButton = QtWidgets.QPushButton(translate("PickGuide", "Other plan"))
            self.planButton.setFocusPolicy(QtCore.Qt.NoFocus)
            self.planButton.setToolTip(translate("PickGuide", "Look at the next plan of this step, to move its points"))
            self.planButton.clicked.connect(lambda: otherPlan())
            buttons.addWidget(self.planButton)
        self.validateButton = None
        if validate is not None:
            self.validateButton = QtWidgets.QPushButton(translate("PickGuide", "Validate"))
            self.validateButton.setFocusPolicy(QtCore.Qt.NoFocus)
            self.validateButton.setToolTip(translate("PickGuide", "Apply the points (available when all are entered)"))
            self.validateButton.setEnabled(False)
            self.validateButton.clicked.connect(self._validate)
            buttons.addWidget(self.validateButton)
        button = QtWidgets.QPushButton(translate("PickGuide", "Cancel (Escape)"))
        button.setFocusPolicy(QtCore.Qt.NoFocus)
        button.clicked.connect(self._cancel)
        buttons.addWidget(button)
        layout.addLayout(buttons)
        self.cancelButton = button
        self.setCurrent(0)
        self.window.adjustSize()
        self.place()
        self.window.show()
        self.window.raise_()

    def place(self):
        """At the top right of the main window, under its toolbars."""
        parent = self.window.parentWidget()
        if parent is not None:
            area = parent.geometry()
            self.window.move(area.right() - self.window.width() - 24, area.top() + 120)

    def setCurrent(self, index, entered=None):
        """Move to the point ``index`` (the points before it are ticked; ``entered``: the ticked ones when it is not simply those before)."""
        from PySide import QtWidgets

        self.index = None if index is None else max(0, min(index, len(self.labels)))
        self.entered = set(range(self.index or 0)) if entered is None else set(entered)
        if self.resumeButton is not None:
            self.resumeButton.setVisible(self.index is None)
        self.notice.hide()
        self.current.setText(headline(self.labels, self.index, self.entered))
        self.list.clear()
        for mark, label in progress(self.labels, self.index, self.entered):
            item = QtWidgets.QListWidgetItem("%s  %s" % (mark, label))
            if mark == CURRENT:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            self.list.addItem(item)
        if self.index is not None and self.index < self.list.count():
            self.list.scrollToItem(self.list.item(self.index))

    def _showTable(self, shown):
        self.table.setVisible(shown)
        if shown:
            # the table takes the keyboard: the window must be able to
            self.window.activateWindow()
            self.fillTable()
        else:
            self._table[2](None)
        self.window.adjustSize()

    def fillTable(self):
        """Show the coordinates as they are now."""
        if self.table is None or self.table.isHidden():
            return
        from PySide import QtCore, QtWidgets

        self._filling = True
        for row, (label, at) in enumerate(zip(self.labels, self._table[0]())):
            values = [label] + (["", ""] if at is None else ["%.1f" % v for v in at])
            for column, text in enumerate(values):
                item = self.table.item(row, column)
                if item is None:
                    item = QtWidgets.QTableWidgetItem()
                    if column == 0:
                        item.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
                        item.setToolTip(label)
                    self.table.setItem(row, column, item)
                if item.text() != text:
                    item.setText(text)
        self._filling = False

    def _onCell(self, item):
        """A coordinate was typed: applied once the line has both."""
        if self._filling:
            return
        row = item.row()
        try:
            x, y = (float(self.table.item(row, c).text().replace(",", ".")) for c in (1, 2))
        except (AttributeError, ValueError):
            return
        if not self._table[1](row, x, y):
            self.setNotice(translate("PickGuide", "Enter the points in the order of the list."))
            return
        self._table[2](row)

    def setReady(self, ready):
        """Allow Validate (all the points are entered)."""
        if self.validateButton is not None:
            self.validateButton.setEnabled(bool(ready))

    def setNotice(self, text):
        """Show a problem in the panel (a refused value): the points stay, the user redoes the wrong one."""
        self.notice.setText(text)
        self.notice.setVisible(bool(text))
        self.window.adjustSize()

    def _select(self, row):
        """A line of the list was clicked: a point already entered is entered again (or the next one of the sequence is gone to)."""
        next_one = next((i for i in range(len(self.labels)) if i not in self.entered), None)
        if self.select is not None and (row in self.entered or row == next_one):
            self.select(row)

    def _resume(self):
        if self.resume is not None:
            self.resume()

    def _validate(self):
        if self.validate is not None:
            self.validate()

    def _cancel(self):
        if self.cancel is not None:
            self.cancel()

    def isVisible(self):
        try:
            return self.window.isVisible()
        except RuntimeError:  # already deleted
            return False

    def close(self):
        try:
            self.window.close()
            self.window.deleteLater()
        except RuntimeError:
            pass
