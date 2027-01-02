"""Planform quantities of one lifting surface. Pure Python, no FreeCAD (roadmap 8.0.6).

A surface is described by its **stations** from the root to the tip, along the half-span ``y``:
``(y, chord)`` or ``(y, chord, x_le)`` where ``x_le`` is the x of the leading edge (the sweep; default 0).
Between two stations the chord and the leading edge are straight: the integrals below are **exact** for that
polyline (Simpson's rule is exact for the quadratic products involved). An elliptic planform is therefore
approximated by its stations, more of them giving a closer area.

Quantities (areas and lengths in the unit of the stations, mm in the workbench):

* ``semi_span`` ``s = y_tip - y_root``; ``span`` ``b = 2 s`` when ``symmetric`` (a half-surface mirrored), else ``s``
* ``area`` ``S``: projected planform area, ``2 x`` the half area when ``symmetric``
* ``aspect_ratio`` ``b^2 / S``
* ``taper`` ``c_tip / c_root``
* ``mean_chord`` ``S / b``
* ``mac`` the mean aerodynamic chord ``(1/S_h) * integral(c^2 dy)`` and ``mac_y`` (its span position from the
  root) ``(1/S_h) * integral(c y dy)``, ``mac_x_le`` the x of its leading edge ``(1/S_h) * integral(c x_le dy)``;
  ``S_h`` is the area of the half-surface, the three values are the same for the half and for the whole surface.
"""

import math

__all__ = ["SurfaceError", "surface_quantities", "elliptic_stations"]


class SurfaceError(ValueError):
    """The stations cannot describe a surface (the message says why)."""


def _clean(stations):
    rows = []
    for k, s in enumerate(stations):
        try:
            values = [float(v) for v in s]
        except (TypeError, ValueError):
            raise SurfaceError("station %d is not made of numbers: %r" % (k + 1, s))
        if len(values) == 2:
            values.append(0.0)
        if len(values) != 3 or not all(math.isfinite(v) for v in values):
            raise SurfaceError("station %d must be (y, chord) or (y, chord, x_le): %r" % (k + 1, s))
        rows.append(tuple(values))
    if len(rows) < 2:
        raise SurfaceError("a surface needs at least two stations (root and tip)")
    for a, b in zip(rows, rows[1:]):
        if b[0] <= a[0]:
            raise SurfaceError("the stations must go from the root to the tip (y increasing): %.6g then %.6g" % (a[0], b[0]))
    if any(r[1] < 0 for r in rows):
        raise SurfaceError("a chord cannot be negative")
    if rows[0][1] <= 0:
        raise SurfaceError("the root chord must be positive")
    return rows


def _simpson(f, a, b):
    """Integral of a polynomial of degree <= 3 on [a, b] (exact)."""
    return (b - a) / 6.0 * (f(a) + 4.0 * f((a + b) / 2.0) + f(b))


def surface_quantities(stations, symmetric=True):
    """The planform quantities of the surface described by ``stations`` (see the module docstring).

    Returns a ``dict`` (floats and one bool). ``SurfaceError`` when the stations are not a surface."""
    rows = _clean(stations)
    y0 = rows[0][0]
    area_half = c2 = cy = cx = 0.0
    for (ya, ca, xa), (yb, cb, xb) in zip(rows, rows[1:]):
        h = yb - ya

        def chord(y, ya=ya, ca=ca, h=h, cb=cb):
            return ca + (cb - ca) * (y - ya) / h

        def lead(y, ya=ya, xa=xa, h=h, xb=xb):
            return xa + (xb - xa) * (y - ya) / h

        area_half += _simpson(chord, ya, yb)
        c2 += _simpson(lambda y: chord(y) ** 2, ya, yb)
        cy += _simpson(lambda y: chord(y) * (y - y0), ya, yb)
        cx += _simpson(lambda y: chord(y) * lead(y), ya, yb)
    if area_half <= 0:
        raise SurfaceError("the surface has no area")
    semi = rows[-1][0] - y0
    span = 2.0 * semi if symmetric else semi
    area = 2.0 * area_half if symmetric else area_half
    return {
        "symmetric": bool(symmetric),
        "semi_span": semi,
        "span": span,
        "area": area,
        "aspect_ratio": span * span / area,
        "root_chord": rows[0][1],
        "tip_chord": rows[-1][1],
        "taper": rows[-1][1] / rows[0][1],
        "mean_chord": area / span,
        "mac": c2 / area_half,
        "mac_y": cy / area_half,
        "mac_x_le": cx / area_half,
    }


def elliptic_stations(root_chord, semi_span, count=101, min_tip_chord=None):
    """Stations of a semi-elliptic planform ``c0 * sqrt(1 - (y/s)^2)``, ``count`` of them from y = 0 to the tip,
    the tip chord kept at ``min_tip_chord`` (default 1 % of the root chord, like ``MinTipChord`` of the panels)
    so that it never closes to zero. Stations are denser near the tip, where the ellipse bends."""
    if count < 2 or root_chord <= 0 or semi_span <= 0:
        raise SurfaceError("an elliptic planform needs count >= 2, a positive root chord and a positive semi-span")
    floor = 0.01 * root_chord if min_tip_chord is None else float(min_tip_chord)
    out = []
    for i in range(count):
        t = math.sin(math.pi / 2.0 * i / (count - 1))  # y / s, dense near the tip
        out.append((t * semi_span, max(floor, root_chord * math.sqrt(max(0.0, 1.0 - t * t)))))
    return out
