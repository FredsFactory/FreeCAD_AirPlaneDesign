"""The guide that stays on the screen while points are clicked on the plans (roadmap 0.8.4).

A wizard hides itself while the 3D view is clicked, and a line in the status bar is easy to miss. ``PickGuide`` is a small tool window that floats at the top right of the
main window, takes no focus (the clicks go to the 3D view) and says: which point is being entered (*Point 2 of 6: ...*), the list of all the points with the done ones
ticked, a few words on how to do it, and a Cancel button (Escape does the same in the 3D view).

``setCurrent(index)`` moves to the point ``index`` (0-based; ``len(labels)`` means all done); ``close()`` removes it. It holds no state about the clicks: the picker tells it.
"""

__title__ = "AirPlaneDesign - guide while picking points"

from airplanedesign.i18n import translate

DONE, CURRENT, TODO = "✓", "▶", "•"  # check mark, play, bullet


def progress(labels, index):
    """The lines of the list for the point ``index`` being entered: ``[(mark, label)]``."""
    return [(DONE if i < index else CURRENT if i == index else TODO, label) for i, label in enumerate(labels)]


def headline(labels, index):
    """The sentence that names the point being entered."""
    if index >= len(labels):
        return translate("PickGuide", "All the points are entered.")
    return translate("PickGuide", "Point %d of %d: %s") % (index + 1, len(labels), labels[index])


class PickGuide:
    """The floating panel. ``labels``: what each point is (one text per click); ``explanation``: a few words on how to do it; ``cancel``: called by the Cancel button."""

    def __init__(self, parent, title, labels, explanation="", cancel=None):
        from PySide import QtCore, QtWidgets

        self.labels, self.index, self.cancel = list(labels), 0, cancel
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
        self.list.setMaximumHeight(min(220, 24 * max(len(self.labels), 2) + 8))
        layout.addWidget(self.list)
        self.explanationLabel = QtWidgets.QLabel(explanation)
        self.explanationLabel.setWordWrap(True)
        layout.addWidget(self.explanationLabel)
        button = QtWidgets.QPushButton(translate("PickGuide", "Cancel (Escape)"))
        button.setFocusPolicy(QtCore.Qt.NoFocus)
        button.clicked.connect(self._cancel)
        layout.addWidget(button)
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

    def setCurrent(self, index):
        """Move to the point ``index`` (the points before it are ticked)."""
        from PySide import QtWidgets

        self.index = max(0, min(index, len(self.labels)))
        self.current.setText(headline(self.labels, self.index))
        self.list.clear()
        for mark, label in progress(self.labels, self.index):
            item = QtWidgets.QListWidgetItem("%s  %s" % (mark, label))
            if mark == CURRENT:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            self.list.addItem(item)
        if self.index < self.list.count():
            self.list.scrollToItem(self.list.item(self.index))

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
