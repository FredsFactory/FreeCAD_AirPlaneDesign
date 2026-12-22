"""Airfoil profile specification, validation, points and statistics — pure Python
(no FreeCAD import), shared by the rib editor and its tests.

A *spec* is a dict::

    source          "naca" or "dat"
    naca            NACA 4 / 5 digit code            (source "naca")
    points          points per surface of that code  (source "naca")
    finite_te       finite trailing edge             (source "naca")
    dat             path of a .dat file              (source "dat")
    use_spline      draw the outline as B-splines
    split_spline    one spline per side
    thickness       extrusion of the rib (mm, 0 = flat face)
    thickness_side  "+Y", "centered" or "-Y"
"""

import os
import re

from .airfoil_dat import read_dat_file
from .naca import naca_points

SIDES = ("+Y", "centered", "-Y")


def validate(spec):
    """Why ``spec`` cannot give a profile (text), or ``None`` when it can."""
    if spec.get("source") == "naca":
        code = str(spec.get("naca", "")).strip()
        if not re.fullmatch(r"\d{4}|\d{5}", code):
            return "NACA %s is not a 4 or 5 digit code" % (code or "(empty)")
        if (code[2:] if len(code) == 4 else code[3:]) in ("00", "0"):
            return "NACA %s has no thickness (the last two digits are 00)" % code
        if int(spec.get("points", 0)) < 5:
            return "the number of points of a NACA profile must be at least 5"
        try:
            naca_points(code, int(spec["points"]), bool(spec.get("finite_te")), True)
        except Exception as exc:
            return "NACA %s cannot be generated (%s)" % (code, exc)
    elif spec.get("source") == "dat":
        path = str(spec.get("dat", "")).strip()
        if not path:
            return "choose a profile file or type a NACA code"
        if not os.path.isfile(path):
            return "the profile file does not exist: %s" % path
        try:
            read_dat_file(path)
        except Exception as exc:
            return str(exc)
    else:
        return "the profile source must be 'naca' or 'dat'"
    if float(spec.get("thickness", 0)) < 0:
        return "the thickness cannot be negative"
    if spec.get("thickness_side", "+Y") not in SIDES:
        return "the thickness side must be one of %s" % ", ".join(SIDES)
    return None


def points(spec):
    """``[(x, z), ...]`` of the profile for a chord of 1, trailing edge -> upper
    side -> leading edge -> lower side. Raises ``ValueError`` if ``spec`` is wrong."""
    problem = validate(spec)
    if problem:
        raise ValueError(problem)
    if spec["source"] == "naca":
        return [tuple(p) for p in naca_points(str(spec["naca"]).strip(), int(spec["points"]), bool(spec.get("finite_te")), True)]
    pts, _ignored = read_dat_file(spec["dat"])
    return [tuple(p) for p in pts]


def profile_name(spec):
    """A name for the profile of ``spec``: ``NACA 2412`` or the name of the ``.dat`` file."""
    if spec.get("source") == "naca":
        return "NACA " + str(spec.get("naca", "")).strip()
    return os.path.splitext(os.path.basename(str(spec.get("dat", ""))))[0] or "profile"


def _interp(xs, zs, x):
    """Linear interpolation of z at x on an ascending ``xs``."""
    if x <= xs[0]:
        return zs[0]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            span = xs[i] - xs[i - 1]
            return zs[i - 1] if span == 0 else zs[i - 1] + (zs[i] - zs[i - 1]) * (x - xs[i - 1]) / span
    return zs[-1]


def stats(pts):
    """Thickness and camber of a profile given as ``(x, z)`` points (chord 1):
    ``thickness`` (max, fraction of the chord) at ``x_thickness``, ``camber`` (max
    of the mean line, signed) at ``x_camber``, ``n`` points, ``leading`` /
    ``trailing`` x."""
    i = min(range(len(pts)), key=lambda k: pts[k][0])  # leading edge
    upper = sorted(pts[: i + 1])  # trailing edge ... leading edge, by x
    lower = sorted(pts[i:])
    ux, uz = [p[0] for p in upper], [p[1] for p in upper]
    lx, lz = [p[0] for p in lower], [p[1] for p in lower]
    grid = sorted(set(ux) | set(lx))
    best_t = (0.0, 0.0)
    best_c = (0.0, 0.0)
    for x in grid:
        zu, zl = _interp(ux, uz, x), _interp(lx, lz, x)
        if zu - zl > best_t[0]:
            best_t = (zu - zl, x)
        if abs((zu + zl) / 2) > abs(best_c[0]):
            best_c = ((zu + zl) / 2, x)
    return {
        "thickness": best_t[0],
        "x_thickness": best_t[1],
        "camber": best_c[0],
        "x_camber": best_c[1],
        "n": len(pts),
        "leading": pts[i][0],
        "trailing": max(p[0] for p in pts),
    }
