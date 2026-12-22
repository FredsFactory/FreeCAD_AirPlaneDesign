"""Blend two airfoils: the profile of a rib standing between a root rib and a tip rib that have
different airfoils. Pure Python, no FreeCAD.

A profile is a list of ``(x, z)`` points in unit chord, in the Selig order that the rest of the
workbench uses: from the trailing edge along the upper surface to the leading edge, then back along
the lower surface to the trailing edge.

``blend_profiles(a, b, t)`` is ``a`` at ``t = 0`` and ``b`` at ``t = 1``. Two profiles with the same
points in x (the same airfoil, or two airfoils generated with the same number of points) are blended
point by point, so that blending a profile with itself returns it exactly. Otherwise both are
resampled on a common cosine grid, one surface at a time.
"""
import math

TOLERANCE = 1e-9


def same_profile(a, b, tol=1e-9):
    """True if the two profiles are the same points (same count, same x and z)."""
    return len(a) == len(b) and all(abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol for p, q in zip(a, b))


def has_selig_order(points):
    """True if the points run trailing edge -> upper surface -> leading edge -> lower surface -> trailing edge."""
    if len(points) < 5:
        return False
    leading = min(range(len(points)), key=lambda i: points[i][0])
    return 0 < leading < len(points) - 1 and points[0][0] > points[leading][0] and points[-1][0] > points[leading][0]


def _split(points):
    """(upper, lower), both from the leading edge to the trailing edge (x increasing)."""
    leading = min(range(len(points)), key=lambda i: points[i][0])
    upper = list(reversed(points[: leading + 1]))
    lower = list(points[leading:])
    return upper, lower


def _z_at(surface, x):
    """z of a surface (x increasing) at ``x``, linear between its points."""
    if x <= surface[0][0]:
        return surface[0][1]
    if x >= surface[-1][0]:
        return surface[-1][1]
    low, high = 0, len(surface) - 1
    while high - low > 1:
        middle = (low + high) // 2
        if surface[middle][0] <= x:
            low = middle
        else:
            high = middle
    (x0, z0), (x1, z1) = surface[low], surface[high]
    if x1 - x0 <= TOLERANCE:
        return z0
    return z0 + (z1 - z0) * (x - x0) / (x1 - x0)


def _cosine_grid(count):
    return [(1.0 - math.cos(math.pi * i / (count - 1))) / 2.0 for i in range(count)]


def blend_profiles(a, b, t):
    """Profile between ``a`` (t = 0) and ``b`` (t = 1), as a list of ``(x, z)``.

    ``ValueError`` when a profile is not in the order described in the module docstring."""
    t = min(1.0, max(0.0, float(t)))
    a = [(float(x), float(z)) for x, z in a]
    b = [(float(x), float(z)) for x, z in b]
    if same_profile(a, b):
        return a
    if not (has_selig_order(a) and has_selig_order(b)):
        raise ValueError("a profile is not in trailing edge -> upper -> leading edge -> lower order")
    if t <= 0.0:
        return a  # the ends are the profiles themselves, not a resampling of them
    if t >= 1.0:
        return b
    if len(a) == len(b) and all(abs(p[0] - q[0]) <= TOLERANCE for p, q in zip(a, b)):
        return [(p[0], (1.0 - t) * p[1] + t * q[1]) for p, q in zip(a, b)]  # same x: point by point
    upper_a, lower_a = _split(a)
    upper_b, lower_b = _split(b)
    count = max(len(upper_a), len(upper_b), len(lower_a), len(lower_b))
    xs = _cosine_grid(count)
    upper = [(x, (1.0 - t) * _z_at(upper_a, x) + t * _z_at(upper_b, x)) for x in xs]
    lower = [(x, (1.0 - t) * _z_at(lower_a, x) + t * _z_at(lower_b, x)) for x in xs]
    return list(reversed(upper)) + lower[1:]
