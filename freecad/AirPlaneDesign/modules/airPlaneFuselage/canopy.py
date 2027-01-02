"""The canopy: a bubble of its own on top of the fuselage (roadmap 8.7.14), given by the line of its top on the profile and its width."""

__title__ = "AirPlaneDesign - the canopy"

import math

import FreeCAD
import Part

from freecad.AirPlaneDesign.core import fuselage as F
from freecad.AirPlaneDesign.i18n import translate

from . import fuselageObject as FO

GROUP = "Canopy"
SECTIONS_ALONG = 16


def isCanopy(obj):
    return type(getattr(obj, "Proxy", None)).__name__ == "Canopy"


def canopyOf(body):
    return next((o for o in body.Document.Objects if isCanopy(o) and o.Fuselage is body), None)


def values(obj):
    """``{"points": [[x, z]], "width", "frames"}`` of the canopy ``obj``."""
    return {"points": [[float(p.x), float(p.z)] for p in obj.Points], "width": float(obj.Width), "frames": bool(obj.Frames)}


def check(body, points, width):
    """The points and width of a canopy of ``body``, as floats; ``ValueError`` when they make none."""
    stations = FO.stationsOf(body)
    try:
        points = [(float(x), float(z)) for x, z in points]
        width = float(width)
    except (TypeError, ValueError):
        raise ValueError(translate("Fuselage", "the canopy is given by points [x, z] and a width"))
    if len(points) < 3 or any(b[0] <= a[0] for a, b in zip(points, points[1:])):
        raise ValueError(translate("Fuselage", "the top of the canopy needs three points or more, from the front to the back"))
    if not stations[0]["x"] < points[0][0] < points[-1][0] < stations[-1]["x"]:
        raise ValueError(translate("Fuselage", "the canopy must lie between the nose and the tail"))
    if width <= 0:
        raise ValueError(translate("Fuselage", "the canopy needs a width"))
    return points, width


def solidOf(stations, fuselage, points, width):
    """The bubble, in the frame of the fuselage whose whole loft is ``fuselage``: what is above its skin."""
    xs = [s["x"] for s in stations]
    curve = {k: ([s[k] for s in stations], F.tangents(xs, [s[k] for s in stations])) for k in ("width", "height", "z")}

    def at(key, x):
        ys, d = curve[key]
        i = max([0] + [k for k in range(len(xs) - 1) if xs[k] <= x])
        return F.hermite(xs[i], xs[i + 1], ys[i], ys[i + 1], d[i], d[i + 1], x)

    px, pz = [p[0] for p in points], [p[1] for p in points]
    slopes = F.tangents(px, pz)

    def top(x):
        i = max([0] + [k for k in range(len(px) - 1) if px[k] <= x])
        return F.hermite(px[i], px[i + 1], pz[i], pz[i + 1], slopes[i], slopes[i + 1], x)

    places = [px[0] + (px[-1] - px[0]) * k / float(SECTIONS_ALONG) for k in range(SECTIONS_ALONG + 1)]
    heights = [max(top(x) - at("z", x) - at("height", x) / 2.0, 0.0) for x in places]
    highest = max(heights)
    if highest < 2.0:
        raise ValueError(translate("Fuselage", "the top of the canopy is not above the fuselage"))
    wires = []
    for x, h in zip(places, heights):
        half = max(min(width / 2.0 * math.sqrt(h / highest), 0.45 * at("width", x)), 1.0)
        skin = at("z", x) + at("height", x) / 2.0 * math.sqrt(max(1.0 - (2.0 * half / at("width", x)) ** 2, 0.0))
        base = skin - 3.0  # inside the fuselage: the cut leaves what is above the skin
        crown = max(top(x), at("z", x) + at("height", x) / 2.0 + 0.5)
        arc = [FreeCAD.Vector(x, half * math.cos(math.pi * k / 24.0), base + (crown - base) * math.sin(math.pi * k / 24.0)) for k in range(25)]
        curveOf = Part.BSplineCurve()
        curveOf.interpolate(arc)
        wires.append(Part.Wire([curveOf.toShape(), Part.makeLine(arc[-1], arc[0])]))
    loft = Part.makeLoft(wires, True, True)
    if loft.Volume < 0:
        loft.reverse()
    bubble = loft.cut(fuselage)
    pieces = [s for s in bubble.Solids if s.Volume > 100.0]
    if not bubble.isValid() or not pieces:
        raise ValueError(translate("Fuselage", "the canopy cannot be made on this fuselage: change its points or its width"))
    return max(pieces, key=lambda s: s.Volume)


class Canopy:
    def __init__(self, obj, body):
        obj.Proxy = self
        obj.addProperty("App::PropertyLink", "Fuselage", GROUP, "The fuselage it is on").Fuselage = body
        obj.addProperty("App::PropertyVectorList", "Points", GROUP, "The top of the canopy on the profile, from the front to the back (x and z, mm)")
        obj.addProperty("App::PropertyFloat", "Width", GROUP, "Its greatest width (mm)")
        obj.addProperty("App::PropertyBool", "Frames", GROUP, "A frame of the canopy on every former under it").Frames = True

    def execute(self, obj):
        from . import fuselageStructure as FS

        body = obj.Fuselage
        data = values(obj)
        points, width = check(body, data["points"], data["width"])
        obj.Shape = FS._bubble(body, {"points": [list(p) for p in points], "width": width, "frames": data["frames"]}).copy()
        obj.Placement = body.Placement

    def dumps(self):
        return None

    def loads(self, state):
        return None
