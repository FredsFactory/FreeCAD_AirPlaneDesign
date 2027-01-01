"""Polar of an airfoil (roadmap 8.5.2, 8.5.3). No Qt; FreeCAD is only looked up when it is there.

``Analyzer`` is what the workbench knows of a solver: points of a profile of chord 1 in, one result per angle of attack
out. ``FlexFoilAnalyzer`` runs FlexFoil (https://github.com/flexcompute/flexfoil) in a process of its own: a solver
that crashes or loops cannot take FreeCAD with it. The engine is not shipped with the workbench (roadmap 8.5.5): it is
looked for in ``engine_dir()``.
"""

import json
import math
import os
import subprocess
import sys
from collections import namedtuple

ENGINE_ENV = "AIRPLANEDESIGN_FLEXFOIL_DIR"  # folder that holds the ``flexfoil`` package
PYTHON_ENV = "AIRPLANEDESIGN_PYTHON"  # interpreter of the process, when the one of FreeCAD is not found
MAX_ALPHAS = 200
MAX_ABS_ALPHA = 90.0
CHUNK = 4  # angles solved between two progress lines
AIR_KINEMATIC_VISCOSITY = 1.46e-5  # m2/s, at 15 degrees C at sea level
_WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flexfoil_worker.py")


class AnalysisError(RuntimeError):
    """The polar cannot be computed; the message says why."""


def sweep(start, end, step):
    """The angles from ``start`` to ``end`` every ``step`` degrees, both ends included when they fall on a step."""
    start, end, step = float(start), float(end), float(step)
    if not all(math.isfinite(v) for v in (start, end, step)) or step <= 0:
        raise AnalysisError("the step of alpha must be a positive number of degrees")
    if end < start:
        raise AnalysisError("the last alpha is lower than the first one")
    if max(abs(start), abs(end)) > MAX_ABS_ALPHA:
        raise AnalysisError("alpha must stay between -%g and %g degrees" % (MAX_ABS_ALPHA, MAX_ABS_ALPHA))
    count = int(math.floor((end - start) / step + 1e-9)) + 1
    if count > MAX_ALPHAS:
        raise AnalysisError("%d points asked, at most %d: use a larger step" % (count, MAX_ALPHAS))
    return [round(start + i * step, 6) for i in range(count)]


def check_conditions(reynolds, mach, ncrit):
    reynolds, mach, ncrit = float(reynolds), float(mach), float(ncrit)
    if not (math.isfinite(reynolds) and reynolds > 0):
        raise AnalysisError("the Reynolds number must be positive")
    if not 0.0 <= mach < 1.0:
        raise AnalysisError("the Mach number must be between 0 and 1 (subsonic)")
    if not (math.isfinite(ncrit) and ncrit > 0):
        raise AnalysisError("ncrit must be positive (9 is usual)")
    return reynolds, mach, ncrit


class Analyzer:
    """What a solver does for the workbench."""

    def polar(self, points, reynolds, alphas, mach=0.0, ncrit=9.0):
        """``points``: ``(x, z)`` of a profile of chord 1, trailing edge -> upper side -> leading edge -> lower side.
        Returns ``{"engine", "points": [{"alpha", "cl", "cd", "cm", "x_tr_upper", "x_tr_lower"}], "failed": [alphas]}``;
        an angle that did not converge is in ``failed`` only. Raises ``AnalysisError``."""
        raise NotImplementedError


def engine_dir():
    """Where FlexFoil is looked for: ``AIRPLANEDESIGN_FLEXFOIL_DIR``, else ``AirPlaneDesign/flexfoil`` in the user data
    folder of FreeCAD."""
    forced = os.environ.get(ENGINE_ENV)
    if forced:
        return forced
    try:
        import FreeCAD

        base = FreeCAD.getUserAppDataDir()
    except ImportError:
        base = os.path.join(os.path.expanduser("~"), ".airplanedesign")
    return os.path.join(base, "AirPlaneDesign", "flexfoil")


def python_executable():
    """A Python interpreter to run the solver: inside FreeCAD ``sys.executable`` may be FreeCAD itself."""
    forced = os.environ.get(PYTHON_ENV)
    if forced:
        return forced
    try:
        import FreeCAD

        home = FreeCAD.getHomePath()
        names = ("python.exe",) if os.name == "nt" else ("python3", "python")
        for name in names:
            candidate = os.path.join(home, "bin", name)
            if os.path.isfile(candidate):
                return candidate
    except ImportError:
        pass
    if "python" in os.path.basename(sys.executable or "").lower():
        return sys.executable
    raise AnalysisError("no Python interpreter found to run the solver: set %s" % PYTHON_ENV)


def reynolds_number(chord_mm, speed):
    """Reynolds number of a chord of ``chord_mm`` millimetres at ``speed`` m/s, in standard air."""
    return float(speed) * float(chord_mm) / 1000.0 / AIR_KINEMATIC_VISCOSITY


Job = namedtuple("Job", "argv env request")  # the process to start and what to write on its stdin


def job(points, reynolds, alphas, mach=0.0, ncrit=9.0, chunk=CHUNK):
    """The process that computes a polar, for ``subprocess`` or ``QProcess``. Raises ``AnalysisError``."""
    reynolds, mach, ncrit = check_conditions(reynolds, mach, ncrit)
    folder = engine_dir()
    if not os.path.isdir(os.path.join(folder, "flexfoil")):
        raise AnalysisError("FlexFoil is not installed: its package is expected in %s (or set %s)" % (folder, ENGINE_ENV))
    request = {"coords": [[float(x), float(z)] for x, z in points], "reynolds": reynolds, "mach": mach,
               "ncrit": ncrit, "alphas": [float(a) for a in alphas], "chunk": int(chunk)}
    env = dict(os.environ, PYTHONPATH=folder)
    env.pop("PYTHONHOME", None)
    return Job([python_executable(), _WORKER], env, json.dumps(request))


def read_line(text):
    """A line of the process: a progress (``"progress"``) or the final answer (``"ok"``), else None."""
    try:
        answer = json.loads(text)
    except ValueError:
        return None
    return answer if isinstance(answer, dict) and ("progress" in answer or "ok" in answer) else None


def result(answer, exit_code, stderr):
    """The polar of the final answer of the process; raises ``AnalysisError`` when there is none or it is an error."""
    if not answer or "ok" not in answer:
        tail = (stderr.strip().splitlines() or ["no message"])[-1]
        raise AnalysisError("the solver stopped without an answer (exit %s): %s" % (exit_code, tail))
    if not answer["ok"]:
        raise AnalysisError("the solver failed: %s" % answer.get("error"))
    return {"engine": answer["engine"], "points": answer["points"], "failed": answer["failed"]}


class FlexFoilAnalyzer(Analyzer):
    def __init__(self, timeout=120):
        self.timeout = timeout

    def polar(self, points, reynolds, alphas, mach=0.0, ncrit=9.0):
        work = job(points, reynolds, alphas, mach, ncrit, chunk=max(len(alphas), 1))  # nobody waits for the progress
        try:
            run = subprocess.run(  # nosec B603 - our own script, no shell, the request goes through stdin
                work.argv, input=work.request, capture_output=True, text=True, env=work.env,
                timeout=self.timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            raise AnalysisError("the solver took more than %g s and was stopped" % self.timeout) from None
        except OSError as exc:
            raise AnalysisError("the solver could not be started: %s" % exc) from None
        answers = [a for a in map(read_line, run.stdout.splitlines()) if a is not None]
        return result(answers[-1] if answers else None, run.returncode, run.stderr)
