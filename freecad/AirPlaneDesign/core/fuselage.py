"""The fuselage as data (roadmap 8.7.1), no FreeCAD: the stations along the axis, their checks, the outline files and the default shape.

A **station** is ``{"x", "width", "height", "z", "shape", "corner_radius", "outline"}``: its position from the nose along the axis (mm, aft), the size of
its section, the height of its centre, the kind of section and, for a free section, its outline as ``[[y, z], ...]`` in a unit box. A width and a height
of 0 make a point: the tip of the nose or of the tail."""

import math

from freecad.AirPlaneDesign.i18n import translate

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


def _tangent(h0, h1, m0, m1):
    """The slope of a curve at its end, from the first two bays (widths ``h``, slopes ``m``), that keeps the shape of the data."""
    d = ((2.0 * h0 + h1) * m0 - h0 * m1) / (h0 + h1)
    if d * m0 <= 0.0:
        return 0.0
    return 3.0 * m0 if m0 * m1 <= 0.0 and abs(d) > abs(3.0 * m0) else d


def tangents(xs, ys):
    """The slopes at the points of a smooth curve through them that never goes past them (Fritsch-Carlson): flat where the values turn,
    a weighted harmonic mean of the two slopes elsewhere."""
    if len(xs) < 2:
        return [0.0] * len(xs)
    h = [b - a for a, b in zip(xs, xs[1:])]
    m = [(ys[i + 1] - ys[i]) / h[i] for i in range(len(h))]
    if len(xs) == 2:
        return [m[0], m[0]]
    inner = []
    for i in range(1, len(xs) - 1):
        if m[i - 1] * m[i] <= 0.0:
            inner.append(0.0)
        else:
            a, b = 2.0 * h[i] + h[i - 1], h[i] + 2.0 * h[i - 1]
            inner.append((a + b) / (a / m[i - 1] + b / m[i]))
    return [_tangent(h[0], h[1], m[0], m[1])] + inner + [_tangent(h[-1], h[-2], m[-1], m[-2])]


def hermite(x0, x1, y0, y1, d0, d1, x):
    """The cubic from ``(x0, y0)`` to ``(x1, y1)`` with the slopes ``d0`` and ``d1``, at ``x``."""
    h = x1 - x0
    t = (x - x0) / h
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * y0 + (t ** 3 - 2 * t ** 2 + t) * h * d0 + (-2 * t ** 3 + 3 * t ** 2) * y1 + (t ** 3 - t ** 2) * h * d1)


def betweenStations(stations, per=4):
    """The sections of a smooth fuselage: the ``stations`` and, between two, ``per - 1`` more, their sizes on curves through the stations
    that never go past them. Returns ``[(i, t, values), ...]``: the bay, the place in it from 0 to 1, and x, width, height, z and
    corner_radius there; a station itself has ``t`` = 0 (the last one: the last bay, ``t`` = 1)."""
    xs = [s["x"] for s in stations]
    keys = ("width", "height", "z", "corner_radius")
    curves = {k: ([s[k] for s in stations], tangents(xs, [s[k] for s in stations])) for k in keys}
    out = []
    for i in range(len(stations) - 1):
        for step in range(per):
            t = step / float(per)
            x = xs[i] + (xs[i + 1] - xs[i]) * t
            values = {k: hermite(xs[i], xs[i + 1], ys[i], ys[i + 1], d[i], d[i + 1], x) for k, (ys, d) in curves.items()}
            values["x"] = x
            out.append((i, t, values))
    out.append((len(stations) - 2, 1.0, dict({k: stations[-1][k] for k in keys}, x=xs[-1])))
    return out


def wellInside(stations, x, y, z, part=0.88):
    """True when ``(x, y, z)`` is surely inside the fuselage through ``stations``: inside the ellipse of ``part`` times the size of the section
    at ``x`` (a rectangle holds it too), taken straight between the two stations around. A free outline may be thinner: half that."""
    if not stations[0]["x"] < x < stations[-1]["x"]:
        return False
    width, height, centre = (_at([(s["x"], s[k]) for s in stations], x) for k in ("width", "height", "z"))
    if width <= 0.0 or height <= 0.0:
        return False
    if any(s["shape"] == "outline" for s in stations):
        part *= 0.5
    return (2.0 * y / width) ** 2 + (2.0 * (z - centre) / height) ** 2 < part ** 2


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


def _at(line, x):
    """The value of the polyline ``line`` = [(x, value), ...] at ``x``; its end values outside its range."""
    if x <= line[0][0]:
        return line[0][1]
    for (xa, a), (xb, b) in zip(line, line[1:]):
        if x <= xb:
            return a + (b - a) * (x - xa) / (xb - xa) if xb > xa else b
    return line[-1][1]


def _polyline(points, name):
    line = [(float(x), float(v)) for x, v in points]
    if len(line) < 2 or any(b[0] < a[0] for a, b in zip(line, line[1:])) or line[-1][0] <= line[0][0]:
        raise ValueError(translate("Fuselage", "%s: click at least two points, from the nose to the tail") % name)
    return line


def stationsFromOutlines(top, bottom, side, count=10, spinner=0.0):
    """``(stations, (x, z) of the nose)`` from the outlines of a fuselage, in mm: ``top`` and ``bottom`` = [(x, z), ...] of the profile, ``side`` =
    [(x, half width), ...] of the top view, each from the nose to the tail. At most ``count`` stations, put where the shape bends most;
    one is at the back of a ``spinner`` of that length, so that the fuselage starts with the section drawn there."""
    top = _polyline(top, translate("Fuselage", "Top outline"))
    bottom = _polyline(bottom, translate("Fuselage", "Bottom outline"))
    side = _polyline([(x, abs(w)) for x, w in side], translate("Fuselage", "Side outline"))
    if int(count) < 2:
        raise ValueError(translate("Fuselage", "at least two stations"))
    x0, x1 = min(top[0][0], bottom[0][0]), max(top[-1][0], bottom[-1][0])

    def shape(x):
        return (_at(top, x), _at(bottom, x), 2.0 * _at(side, x))

    candidates = sorted({x for line in (top, bottom, side) for x, _v in line if x0 < x < x1})
    chosen = [x0, x1]
    if 0 < spinner < (x1 - x0) / 2.0 and int(count) > 2:
        chosen = [x0, x0 + spinner, x1]
    while len(chosen) < int(count):
        worst, best = 0.5, None  # mm: closer than that to a straight line, a point needs no station
        for x in candidates:
            if x in chosen:
                continue
            a = max(c for c in chosen if c < x)
            b = min(c for c in chosen if c > x)
            if min(x - a, b - x) < (x1 - x0) / 100.0:
                continue
            t = (x - a) / (b - a)
            error = max(abs(v - (va + (vb - va) * t)) for v, va, vb in zip(shape(x), shape(a), shape(b)))
            if error > worst:
                worst, best = error, x
        if best is None:
            break
        chosen = sorted(chosen + [best])
    nose_z = sum(shape(x0)[:2]) / 2.0
    out = []
    for x in chosen:
        high, low, width = shape(x)
        height = abs(high - low)
        if width < 1.0 and height < 1.0:
            width = height = 0.0
        else:
            width, height = max(width, 1.0), max(height, 1.0)
        out.append(station(round(x - x0, 2), round(width, 2), round(height, 2), round((high + low) / 2.0 - nose_z, 2)))
    return out, (x0, nose_z)


def aboutAxis(points, axis):
    """``[(x, y), ...]`` of a top view as seen from the axis of the aircraft ``((x, y) of the nose end, (x, y) of the tail end)``: x along the axis
    (from the x of its nose end), y the distance from it, positive on the left of nose -> tail. A plan that is not square is made up for."""
    (x1, y1), (x2, y2) = axis
    length = math.hypot(x2 - x1, y2 - y1)
    if length < 1e-6 or x2 <= x1:
        raise ValueError(translate("Fuselage", "the axis of the aircraft: click its nose end first, then its tail end"))
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    return [(x1 + (x - x1) * ux + (y - y1) * uy, (y - y1) * ux - (x - x1) * uy) for x, y in points]


def tracedSide(dark, size, nose, tail, sign, samples=240, slope=0.5, bend=0.35, outer=0.3):
    """How far the drawing goes from the axis ``nose`` -> ``tail`` (pixels of an image) on one side, ``sign`` +1 left of it on the screen
    (up, for a nose on the left), -1 right: ``[(along, distance), ...]``. ``dark(u, v)`` says whether a pixel is inked, ``size`` = (width,
    height).

    The line kept is the one that, from the tip of the nose to the tail, runs the most on a drawn edge (ink with paper outside of it) without
    turning sharply (dynamic programming): a wing, an undercarriage or a stripe that crosses it is passed by, the outer of two parallel lines
    wins. A proposal to be corrected by hand."""
    width, height = size
    ax, ay = tail[0] - nose[0], tail[1] - nose[1]
    length = math.hypot(ax, ay)
    if length < 10.0:
        raise ValueError(translate("Fuselage", "the nose and the tail are too close to each other"))
    ax, ay = ax / length, ay / length
    nx, ny = ay * sign, -ax * sign
    unit = max(1, int(round(length / 1600.0)))  # a large image is read in coarser steps
    top = int(0.2 * length / unit)
    spacing = length / samples / unit
    paper = max(4, int(length / 160.0))  # thicker than a line: ink that goes on further is a filled area
    steps, fast = max(2, int(math.ceil(slope * spacing))), max(2, int(math.ceil(3.0 * spacing)))

    def ink(along, d):
        u, v = int(round(nose[0] + ax * along + nx * d)), int(round(nose[1] + ay * along + ny * d))
        return 0 <= u < width and 0 <= v < height and dark(u, v)

    def reward(along, d):
        for p in range(d * unit, (d - 1) * unit, -1):
            if p > 0 and ink(along, p) and not ink(along, p + paper):
                return 1.0 + outer * d / max(top, 1)
        return 0.0

    best, back = {(0, 0): 0.0}, []  # (distance, last step) -> score
    drawn = {}
    for i in range(1, samples + 1):
        along = length * i / samples
        tip = i < 0.08 * samples  # a nose opens fast, and as it likes
        limit = fast if tip else steps
        new, came = {}, {}
        for (d, k0), score in best.items():
            previous = max(-limit, min(limit, k0))
            for k in range(-limit, limit + 1):
                e = d + k
                if e < 0 or e > top:
                    continue
                value = score if tip else score - bend * abs(k - previous)
                if value > new.get((e, k), -1e18):
                    new[(e, k)], came[(e, k)] = value, (d, k0)
        for key in new:
            d = key[0]
            if d not in drawn:
                drawn[d] = reward(along, d)
            new[key] += drawn[d]
        drawn = {}
        best = new
        back.append(came)
    key = max(best, key=best.get)
    if best[key] < 3.0:
        raise ValueError(translate("Fuselage", "no outline was found between the nose and the tail"))
    path = [key[0]]
    for came in reversed(back):
        key = came[key]
        path.append(key[0])
    path.reverse()
    return [(length * i / samples, float(d * unit)) for i, d in enumerate(path)]


def tracedPoints(line, nose, tail, sign, count, keep=0.0):
    """``count`` pixels along a line of ``tracedSide``, closer together at the nose; one of them at ``keep`` pixels from the nose, when given."""
    ax, ay = tail[0] - nose[0], tail[1] - nose[1]
    length = math.hypot(ax, ay)
    ax, ay = ax / length, ay / length
    nx, ny = ay * sign, -ax * sign
    places = [length * (i / (count - 1.0)) ** 1.4 for i in range(count)]
    if 0 < keep < length and count > 2:
        places[min(range(1, count - 1), key=lambda i: abs(places[i] - keep))] = keep
        places.sort()
    out = []
    for along in places:
        d = _at(line, along)
        out.append((nose[0] + ax * along + nx * d, nose[1] + ay * along + ny * d))
    return out


def narrowest(one, other):
    """The smaller distance of two lines of ``tracedSide``, wherever either has a point."""
    return [(a, min(_at(one, a), _at(other, a))) for a in sorted({a for a, _d in one} | {a for a, _d in other})]


def draggedStation(stations, index, kind, dx=0.0, dy=0.0, dz=0.0, least=1.0):
    """The station ``index`` after its handle ``kind`` was dragged by (dx, dy, dz), as a new dict.

    "top" / "bottom": that line moves along Z, the other one stays; "side": the width, on both sides; "move": the station along X (between its
    neighbours, ``least`` away) and Z. A dragged size never goes under ``least``; a round section stays round."""
    s = dict(stations[index])
    if kind == "move":
        low = stations[index - 1]["x"] + least if index > 0 else None
        high = stations[index + 1]["x"] - least if index < len(stations) - 1 else None
        x = s["x"] + dx
        if low is not None:
            x = max(x, low)
        if high is not None:
            x = min(x, high)
        s["x"], s["z"] = x, s["z"] + dz
    elif kind == "side":
        s["width"] = max(least, s["width"] + 2.0 * dy)
        if s["shape"] == "round":
            s["height"] = s["width"]
    else:
        sign = 1.0 if kind == "top" else -1.0
        height = max(least, s["height"] + sign * dz)
        s["z"] += sign * (height - s["height"]) / 2.0
        s["height"] = height
        if s["shape"] == "round":
            s["width"] = height
    return s


def insertedStation(stations, index):
    """The stations with a new one half way between ``index`` and the next (the previous one after the last), of the mean size of the two."""
    i = min(max(index, 0), len(stations) - 2)
    a, b = stations[i], stations[i + 1]
    new = dict(b if isPoint(a) else a)
    for key in ("x", "width", "height", "z"):
        new[key] = (a[key] + b[key]) / 2.0
    return stations[: i + 1] + [new] + stations[i + 1 :]


# ---------------------------------------------------------------------- segments: what lies between two stations (roadmap 8.7.4b)
END_FIELDS = ("width", "height", "z", "shape", "corner_radius")
SEGMENT_FIELDS = ("length",) + tuple("%s_%s" % (end, field) for end in ("start", "end") for field in END_FIELDS)


def segmentsOf(stations):
    """The segments of a fuselage, from the nose: one between each station and the next, with its ``length``, ``x`` (where it starts) and the
    section at each end (``start_width``, ..., ``end_corner_radius``). Two neighbours share a section."""
    out = []
    for a, b in zip(stations, stations[1:]):
        segment = {"x": a["x"], "length": b["x"] - a["x"]}
        for end, station_ in (("start", a), ("end", b)):
            for field in END_FIELDS:
                segment["%s_%s" % (end, field)] = station_[field]
        out.append(segment)
    return out


def _segment(stations, index):
    if not 0 <= index < len(stations) - 1:
        raise ValueError(translate("Fuselage", "there is no segment %d") % (index + 1))


def setSegment(stations, index, field, value):
    """The stations with ``field`` of the segment ``index`` changed. A new ``length`` moves everything behind it."""
    _segment(stations, index)
    if field not in SEGMENT_FIELDS:
        raise ValueError(translate("Fuselage", "a segment has no value %s") % field)
    out = [dict(s) for s in stations]
    if field == "length":
        if not float(value) > 0:
            raise ValueError(translate("Fuselage", "a segment needs a length"))
        move = float(value) - (out[index + 1]["x"] - out[index]["x"])
        for s in out[index + 1 :]:
            s["x"] += move
        return out
    end, name = field.split("_", 1)
    s = out[index if end == "start" else index + 1]
    s[name] = value
    if name == "height" and s["shape"] == "round":
        s["width"] = value
    return out


def splitSegment(stations, index):
    """The segment ``index`` cut in two equal parts; the shape stays about the same."""
    _segment(stations, index)
    return insertedStation(stations, index)


def duplicateSegment(stations, index):
    """A segment of the same length after ``index``; what is behind moves back. It ends with the section ``index`` starts with when the copy
    would otherwise end in a point in the middle of the fuselage."""
    _segment(stations, index)
    out = [dict(s) for s in stations]
    length = out[index + 1]["x"] - out[index]["x"]
    new = dict(out[index + 1])
    if isPoint(new):
        new = dict(out[index])
        new["x"] = out[index + 1]["x"]
        for s in out[index + 1 :]:
            s["x"] += length
        return out[: index + 1] + [new] + out[index + 1 :]
    new["x"] += length
    for s in out[index + 2 :]:
        s["x"] += length
    return out[: index + 2] + [new] + out[index + 2 :]


def removeSegment(stations, index):
    """Without the segment ``index``: the next one takes its place in the length (the fuselage stays as long); the last one is cut off."""
    _segment(stations, index)
    if len(stations) <= 2:
        raise ValueError(translate("Fuselage", "a fuselage keeps at least one segment"))
    out = [dict(s) for s in stations]
    del out[index + 1]
    return out
