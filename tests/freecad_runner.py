"""Shared helpers to run a script in a separate ``freecadcmd`` process and judge it.

Two rules (roadmap step 7.0):

* A script is judged on **its exit code and an explicit marker** (``ALL OK``), never on
  the exit code alone: ``freecadcmd`` returns 0 after an uncaught exception.
* When ``REQUIRE_FREECAD=1`` (set by the CI job that installs FreeCAD) a missing
  ``freecadcmd`` is a **failure**, not a silent skip.
"""
import os
import shutil
import subprocess

import pytest

_MAC = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"


def freecadcmd_path():
    """Path of ``freecadcmd`` (``FREECADCMD`` env var, ``PATH``, then the macOS app)."""
    return os.environ.get("FREECADCMD") or shutil.which("freecadcmd") or _MAC


FREECADCMD = freecadcmd_path()


def freecad_required():
    return os.environ.get("REQUIRE_FREECAD") == "1"


def freecad_available():
    return os.path.exists(FREECADCMD)


# Skipped when FreeCAD is absent, except when the environment requires it: then the
# test runs and fails on the missing executable instead of hiding the problem.
needs_freecad = pytest.mark.skipif(
    not freecad_available() and not freecad_required(),
    reason="freecadcmd not found (set REQUIRE_FREECAD=1 to make this a failure)",
)


def run_script(script, timeout=300, cwd=None, **env):
    """Run ``script`` in ``freecadcmd`` and return the completed process.

    Qt is forced offscreen so a dialog never needs a display."""
    environment = {
        **os.environ,
        "QT_QPA_PLATFORM": os.environ.get("QT_QPA_PLATFORM", "offscreen"),
        **env,
    }
    try:
        return subprocess.run(
            [FREECADCMD, str(script)],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd,
            env=environment,
        )
    except subprocess.TimeoutExpired as expired:
        # what the script printed says where it was; it comes as bytes even with text=True
        output = expired.stdout or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        pytest.fail("%s timed out after %s seconds, last output:\n%s" % (script, timeout, output[-2000:]), pytrace=False)


def verdict(result, marker="ALL OK"):
    """Return ``None`` when the run passed, else a text explaining why it did not.

    Passed = exit code 0 **and** the marker printed **and** no ``FAIL`` line."""
    out = result.stdout or ""
    err = result.stderr or ""
    fails = [line for line in out.splitlines() if line.startswith("FAIL")]
    if result.returncode != 0:
        return "exit code %s\n%s\n%s" % (result.returncode, out[-1200:], err[-800:])
    if fails:
        return "failed checks:\n" + "\n".join(fails)
    if marker not in out:
        return (
            "exit code 0 but the marker %r is missing (an uncaught exception also "
            "exits 0):\n%s\n%s" % (marker, out[-1200:], err[-800:])
        )
    return None


def assert_passes(result, marker="ALL OK"):
    problem = verdict(result, marker)
    assert problem is None, problem
