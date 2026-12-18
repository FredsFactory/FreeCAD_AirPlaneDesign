"""Airfoil ``.dat`` parsing — pure Python, no FreeCAD import."""

import re

_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
# The .dat format has many flavors (Selig, Lednicer, comma separated...):
# keep only rows made of two numbers, drop titles and other metadata.
_ROW = re.compile(r"^\s*(?P<x>" + _NUM + r")\s*,?\s*(?P<z>" + _NUM + r")\s*$")


def parse_dat_lines(lines):
    """Return ``(points, ignored)`` from the text lines of a ``.dat`` file.

    ``points`` is a list of ``(x, z)`` tuples (x in [-0.01, 1.01], |z| < 1);
    ``ignored`` counts numeric rows outside that range. Lednicer files put the
    point counts ("17. 17.") in the same format as coordinates, so a few
    ignored rows are normal. Raises ``ValueError`` if fewer than 3 points
    remain. When the file lists the upper and lower sides separately, the
    first side is reversed so the profile runs as one continuous contour.
    """
    points = []
    ignored = 0
    for line in lines:
        m = _ROW.match(line)
        if m is None:
            continue
        x, z = float(m.group("x")), float(m.group("z"))
        if (x < 1.01) and (z < 1) and (x > -0.01) and (z > -1):
            points.append((x, z))
        else:
            ignored += 1

    if len(points) < 3:
        raise ValueError(
            "Did not find enough coordinates (found %d, need at least 3)"
            % len(points)
        )

    if points[0:-1].count(points[0]) > 1:
        flippoint = points.index(points[0], 1)
        points[: flippoint + 1] = points[flippoint - 1 :: -1]
    return points, ignored


def read_dat_file(filename):
    """Parse ``filename``; same return value as :func:`parse_dat_lines`."""
    # errors="replace": some .dat headers are not valid UTF-8
    with open(filename, "r", encoding="utf-8", errors="replace") as afile:
        lines = afile.readlines()
    try:
        return parse_dat_lines(lines)
    except ValueError as exc:
        raise ValueError("%s: %s" % (filename, exc)) from None
