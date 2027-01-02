"""Polar of the profile shown by the rib editor (roadmap 8.5): conditions, progress, cancel, curves and table.

The solver is the process of ``analyzer.job``, followed with a ``QProcess`` so that FreeCAD stays usable."""

from PySide import QtCore, QtGui, QtWidgets

from freecad.AirPlaneDesign.analysis import analyzer
from freecad.AirPlaneDesign.core import profile as core
from freecad.AirPlaneDesign.i18n import translate

TIMEOUT_MS = 120000
DEFAULT_SPEED = 12.0  # m/s, an ordinary speed for a model aircraft


class PolarPlot(QtWidgets.QWidget):
    """Cl against alpha (left) and Cl against Cd (right)."""

    MARGIN = 36

    def __init__(self, parent=None):
        super().__init__(parent)
        self.points = []
        self.setMinimumHeight(220)

    def setPoints(self, points):
        self.points = sorted(points, key=lambda p: p["alpha"])
        self.update()

    def paintEvent(self, _event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        half = self.width() / 2.0
        self._curve(painter, QtCore.QRectF(0, 0, half, self.height()), "alpha", "Cl / alpha")
        self._curve(painter, QtCore.QRectF(half, 0, half, self.height()), "cd", "Cl / Cd")
        painter.end()

    def _curve(self, painter, area, key, title):
        text = self.palette().color(QtGui.QPalette.WindowText)
        frame = area.adjusted(self.MARGIN, 18, -8, -18)
        painter.setPen(text)
        painter.drawText(QtCore.QRectF(area.left(), 0, area.width(), 16), QtCore.Qt.AlignCenter, title)
        painter.drawRect(frame)
        if not self.points:
            return
        xs, ys = [p[key] for p in self.points], [p["cl"] for p in self.points]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        dx, dy = (x1 - x0) or 1.0, (y1 - y0) or 1.0

        def at(x, y):
            return QtCore.QPointF(frame.left() + (x - x0) / dx * frame.width(), frame.bottom() - (y - y0) / dy * frame.height())

        painter.drawText(QtCore.QRectF(frame.left(), frame.bottom() + 2, frame.width(), 14), QtCore.Qt.AlignLeft, "%.3g" % x0)
        painter.drawText(QtCore.QRectF(frame.left(), frame.bottom() + 2, frame.width(), 14), QtCore.Qt.AlignRight, "%.3g" % x1)
        painter.drawText(QtCore.QRectF(area.left(), frame.top(), self.MARGIN - 4, 14), QtCore.Qt.AlignRight, "%.2f" % y1)
        painter.drawText(QtCore.QRectF(area.left(), frame.bottom() - 14, self.MARGIN - 4, 14), QtCore.Qt.AlignRight, "%.2f" % y0)
        if y0 < 0 < y1:
            painter.setPen(QtGui.QPen(text, 0, QtCore.Qt.DotLine))
            painter.drawLine(at(x0, 0), at(x1, 0))
        painter.setPen(QtGui.QPen(self.palette().color(QtGui.QPalette.Highlight), 2))
        line = [at(x, y) for x, y in zip(xs, ys)]
        for a, b in zip(line, line[1:]):
            painter.drawLine(a, b)
        for point in line:
            painter.drawEllipse(point, 2, 2)


def _spin(low, high, value, decimals, suffix=""):
    spin = QtWidgets.QDoubleSpinBox()
    spin.setRange(low, high)
    spin.setDecimals(decimals)
    spin.setValue(value)
    spin.setSuffix(suffix)
    return spin


class PolarDialog(QtWidgets.QDialog):
    """``spec``: a ``core.profile`` spec with its ``chord`` in mm. Nothing in the document is changed."""

    def __init__(self, spec, parent=None):
        super().__init__(parent)
        self.spec = dict(spec)
        self._process = None
        self._buffer = ""
        self._answer = None
        self._stopped = ""  # why the process was stopped by us
        self._points = []
        self._failed = []
        self.setObjectName("polarDialog")
        self.setWindowTitle(translate("PolarDialog", "Polar - %s") % core.profile_name(self.spec))
        self.resize(640, 680)
        outer = QtWidgets.QVBoxLayout(self)

        form = QtWidgets.QFormLayout()
        outer.addLayout(form)
        self.speedSpin = _spin(0.5, 340.0, DEFAULT_SPEED, 1, " m/s")
        self.reynoldsSpin = _spin(1000.0, 1e8, 1000.0, 0)
        self.startSpin = _spin(-30.0, 30.0, -4.0, 1, " °")
        self.endSpin = _spin(-30.0, 30.0, 14.0, 1, " °")
        self.stepSpin = _spin(0.1, 10.0, 1.0, 1, " °")
        form.addRow(translate("PolarDialog", "Speed (chord %.0f mm)") % float(self.spec.get("chord", 0)), self.speedSpin)
        form.addRow(translate("PolarDialog", "Reynolds number"), self.reynoldsSpin)
        form.addRow(translate("PolarDialog", "First angle of attack"), self.startSpin)
        form.addRow(translate("PolarDialog", "Last angle of attack"), self.endSpin)
        form.addRow(translate("PolarDialog", "Step"), self.stepSpin)
        self.speedSpin.valueChanged.connect(self._speedChanged)
        self._speedChanged(self.speedSpin.value())

        row = QtWidgets.QHBoxLayout()
        outer.addLayout(row)
        self.computeButton = QtWidgets.QPushButton(translate("PolarDialog", "Compute"))
        self.cancelButton = QtWidgets.QPushButton(translate("PolarDialog", "Cancel"))
        self.cancelButton.setEnabled(False)
        self.progress = QtWidgets.QProgressBar()
        self.progress.setValue(0)
        row.addWidget(self.computeButton)
        row.addWidget(self.cancelButton)
        row.addWidget(self.progress, 1)
        self.computeButton.clicked.connect(self.compute)
        self.cancelButton.clicked.connect(self.cancel)

        self.status = QtWidgets.QLabel("")
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        self.plot = PolarPlot()
        outer.addWidget(self.plot, 1)
        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["alpha", "Cl", "Cd", "Cm", "xtr +", "xtr -"])
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        outer.addWidget(self.table, 1)

        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._timedOut)

    def _speedChanged(self, speed):
        self.reynoldsSpin.setValue(analyzer.reynolds_number(float(self.spec.get("chord", 0)), speed))

    def running(self):
        return self._process is not None

    def compute(self):
        if self.running():
            return
        self._points, self._failed, self._buffer, self._answer, self._stopped = [], [], "", None, ""
        self._show()
        self.progress.setValue(0)
        try:
            alphas = analyzer.sweep(self.startSpin.value(), self.endSpin.value(), self.stepSpin.value())
            work = analyzer.job(core.points(self.spec), self.reynoldsSpin.value(), alphas)
        except (analyzer.AnalysisError, ValueError) as exc:
            self.status.setText(str(exc))
            return
        self.progress.setRange(0, len(alphas))
        self.status.setText(translate("PolarDialog", "Computing..."))
        process = QtCore.QProcess(self)
        environment = QtCore.QProcessEnvironment()
        for key, value in work.env.items():
            environment.insert(key, value)
        process.setProcessEnvironment(environment)
        process.readyReadStandardOutput.connect(self._read)
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._processError)
        self._process = process
        self.computeButton.setEnabled(False)
        self.cancelButton.setEnabled(True)
        self._timer.start(TIMEOUT_MS)
        process.start(work.argv[0], work.argv[1:])
        process.write(work.request.encode("utf-8"))
        process.closeWriteChannel()

    def cancel(self):
        self._stop(translate("PolarDialog", "Cancelled: the points already computed are shown."))

    def _timedOut(self):
        self._stop(translate("PolarDialog", "The solver took too long and was stopped."))

    def _stop(self, why):
        if self._process is not None:
            self._stopped = why
            self._process.kill()

    def _read(self):
        if self._process is None:
            return
        self._buffer += bytes(self._process.readAllStandardOutput()).decode("utf-8", "replace")
        lines = self._buffer.split("\n")
        self._buffer = lines.pop()  # the end of the last line is not there yet
        for answer in map(analyzer.read_line, lines):
            if answer is None:
                continue
            if "progress" in answer:
                self._points += answer["points"]
                self._failed += answer["failed"]
                self.progress.setValue(answer["progress"])
                self._show()
            else:
                self._answer = answer

    def _processError(self, error):
        if error == QtCore.QProcess.FailedToStart:  # there is no "finished" in this case
            self._end(translate("PolarDialog", "The solver could not be started."))

    def _finished(self, exit_code, _status):
        if self._process is None:
            return
        self._read()
        if self._stopped:
            self._end(self._stopped)
            return
        try:
            stderr = bytes(self._process.readAllStandardError()).decode("utf-8", "replace")
            result = analyzer.result(self._answer, exit_code, stderr)
        except analyzer.AnalysisError as exc:
            self._end(str(exc))
            return
        text = translate("PolarDialog", "%d points computed with %s.") % (len(result["points"]), result["engine"])
        if self._failed:
            text += " " + translate("PolarDialog", "Not converged at: %s") % ", ".join("%g°" % a for a in self._failed)
        self._end(text)

    def _end(self, message):
        self._timer.stop()
        process, self._process = self._process, None
        if process is not None:
            process.deleteLater()
        self.computeButton.setEnabled(True)
        self.cancelButton.setEnabled(False)
        self.status.setText(message)

    def _show(self):
        self.plot.setPoints(self._points)
        self.table.setRowCount(len(self._points))
        for row, point in enumerate(self._points):
            values = ("%g" % point["alpha"], "%.4f" % point["cl"], "%.5f" % point["cd"], "%.4f" % point["cm"]) + tuple(
                "-" if point[key] is None else "%.3f" % point[key] for key in ("x_tr_upper", "x_tr_lower"))
            for column, value in enumerate(values):
                self.table.setItem(row, column, QtWidgets.QTableWidgetItem(value))

    def done(self, code):  # Close, Escape and the title bar all come here
        self._stop("")
        if self._process is not None:
            self._process.waitForFinished(2000)
        super().done(code)
