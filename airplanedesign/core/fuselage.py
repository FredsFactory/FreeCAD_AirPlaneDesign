"""The fuselage as data (roadmap 8.7.1), no FreeCAD: the stations along the axis, their checks, the outline files and the default shape.

A **station** is ``{"x", "width", "height", "z", "shape", "corner_radius", "outline"}``: its position from the nose along the axis (mm, aft), the size of
its section, the height of its centre, the kind of section and, for a free section, its outline as ``[[y, z], ...]`` in a unit box. A width and a height
of 0 make a point: the tip of the nose or of the tail."""

from airplanedesign.i18n import translate

SHAPES = ("round", "ellipse", "rectangle", "outline")
# (fraction of the length, fraction of the width, fraction of the height) of a new fuselage
DEFAULT_PROFILE = ((0.0, 0.3, 0.3), (0.1, 0.8, 0.8), (0.3, 1.0, 1.0), (0.65, 0.65, 0.7), (1.0, 0.12, 0.2))


def station(x, width, height=None, z=0.0, shape="ellipse", corner_radius=0.0, outline=None):
    return {"x": float(x), "width": float(width), "height": float(width if height is None else height), "z": float(z), "shape": shape,
            "corner_radius": float(corner_radius), "outline": [list(map(float, p)) for p in (outline or [])]}


def isPoint(s):
    return s["width"] == 0 and s["height"] == 0


def checkStations(stations):
    """The stations completed and checked, or ``ValueError``; a ``round`` section takes its width as height."""
    if not isinstance(stations, (list, tuple)):
        raise ValueError(translate("Fuselage", "the stations are a list"))
    out = []
    for i, given in enumerate(stations):
        unknown = sorted(set(given) - {"x", "width", "height", "z", "shape", "corner_radius", "outline"})
        if unknown:
            raise ValueError(translate("Fuselage", "station %d: unknown value(s) %s") % (i + 1, ", ".join(unknown)))
        if "x" not in given or "width" not in given:
            raise ValueError(translate("Fuselage", "station %d: x and width are needed") % (i + 1))
        s = station(**given)
        if s["shape"] not in SHAPES:
            raise ValueError(translate("Fuselage", "station %d: the shape is one of %s") % (i + 1, ", ".join(SHAPES)))
        if s["shape"] == "round":
            s["height"] = s["width"]
        if s["width"] < 0 or s["height"] < 0 or s["corner_radius"] < 0:
            raise ValueError(translate("Fuselage", "station %d: a size cannot be negative") % (i + 1))
        if (s["width"] == 0) != (s["height"] == 0):
            raise ValueError(translate("Fuselage", "station %d: give a width and a height, or 0 for both (a point)") % (i + 1))
        if s["shape"] == "outline" and len(s["outline"]) < 3 and not isPoint(s):
            raise ValueError(translate("Fuselage", "station %d: import an outline (.dat) first") % (i + 1))
        if out and s["x"] <= out[-1]["x"]:
            raise ValueError(translate("Fuselage", "station %d: the positions must grow from the nose to the tail") % (i + 1))
        out.append(s)
    if len(out) < 2 or all(isPoint(s) for s in out):
        raise ValueError(translate("Fuselage", "a fuselage needs at least two stations, one of them with a section"))
    if any(isPoint(s) for s in out[1:-1]):
        raise ValueError(translate("Fuselage", "only the first and the last station can be a point"))
    return out


def parseOutline(text):
    """The outline of a ``.dat`` text (one ``y z`` per line, other lines ignored), centred and scaled to a box of 1 x 1, counterclockwise."""
    points = []
    for line in text.splitlines():
        fields = line.replace(",", " ").replace(";", " ").split()
        try:
            point = (float(fields[0]), float(fields[1])) if len(fields) == 2 else None
        except ValueError:
            point = None
        if point is not None and (not points or point != points[-1]):
            points.append(point)
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if len(points) < 3:
        raise ValueError(translate("Fuselage", "an outline needs at least three points, one 'y z' per line"))
    low = [min(p[i] for p in points) for i in (0, 1)]
    size = [max(p[i] for p in points) - low[i] for i in (0, 1)]
    if min(size) <= 0:
        raise ValueError(translate("Fuselage", "the outline is flat"))
    unit = [[(p[i] - low[i]) / size[i] - 0.5 for i in (0, 1)] for p in points]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(unit, unit[1:] + unit[:1])) < 0:
        unit.reverse()
    return unit


def defaultStations(length, width, height):
    """A plain fuselage of those dimensions."""
    return [station(fx * length, fw * width, fh * height) for fx, fw, fh in DEFAULT_PROFILE]
