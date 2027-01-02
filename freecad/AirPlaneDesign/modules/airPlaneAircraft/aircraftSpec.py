"""What the aircraft wizard knows and does, without any interface (roadmap 0.8.4).

A **spec** is a plain dict (``newSpec``): name, description, target span, profile of each surface, type of tail (``conventional``: stabiliser and fin; ``v``: a V
tail), the angle of the V, the **anchor points** read on the profile plan (``nose``, ``wing``, ``stabiliser`` / ``vtail``, ``fin``: the leading edge of the root of each
surface, as ``(x, z)`` in mm) and the **planforms** read on the plans (``{surface: rows}``, rows as the wing wizard wants them). What is missing is filled with proportions
of the span (``defaultPoints``, ``defaultRows``), so the wizard works without any plan; the plans make it precise.

``checkSpec`` says what is wrong; ``buildAircraft`` makes the plane, the wing at the origin (its root leading edge) and the tail, each tail surface in a frame of its own
at its anchor point (a fin points up, a V tail is a symmetric surface tilted by the angle of the V), as ONE undo step.
"""

__title__ = "AirPlaneDesign - aircraft wizard core"

import json

import FreeCAD

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

TAILS = ("conventional", "v")
SURFACES = {"conventional": ("wing", "stabiliser", "fin"), "v": ("wing", "vtail")}
DEFAULT_PROFILES = {"wing": "NACA 2412", "stabiliser": "NACA 0009", "fin": "NACA 0009", "vtail": "NACA 0009"}
LABELS = {"wing": QT_TRANSLATE_NOOP("AircraftSpec", "Wing"), "stabiliser": QT_TRANSLATE_NOOP("AircraftSpec", "Stabiliser"), "fin": QT_TRANSLATE_NOOP("AircraftSpec", "Fin"),
          "vtail": QT_TRANSLATE_NOOP("AircraftSpec", "V tail")}
ROLE_OF = {"wing": None, "stabiliser": "stabiliser", "fin": "fin", "vtail": "stabiliser"}  # a V tail is a symmetric surface: a stabiliser tilted
DEFAULT_V_ANGLE = 40.0  # degrees above the horizontal, each half
SPAN_LIMITS = (100.0, 20000.0)
V_LIMITS = (10.0, 80.0)


class SpecError(Exception):
    """The spec cannot make an aircraft (the message says what to change); nothing was built."""


def newSpec():
    return {"name": "Aircraft", "description": "", "span": 1600.0, "tail": "conventional", "vangle": DEFAULT_V_ANGLE,
            "profiles": dict(DEFAULT_PROFILES), "points": {}, "planforms": {},
            "moving": {"wing": [], "stabiliser": "", "fin": "", "vtail": ""}, "extensions": {},
            # the points clicked on the plans, per step, in pixels of their image (they follow a plan that is moved or scaled): the wizard shows them again
            "picks": {},
            # the fuselage (roadmap 8.7.4b): made or not; the wing on it; the seats cut; formers and stringers; the outlines read on the plans
            "fuselage": {"make": False, "position": "low", "seats": True, "structure": True, "outlines": {}, "spinner": 0.0, "spinner_diameter": 0.0}}


def surfacesOf(spec):
    return SURFACES[spec["tail"]]


def _trapezoid(length, mean_chord, taper, sweep_fraction, ribs_per=80.0):
    root = mean_chord * 2.0 / (1.0 + taper)
    tip = root * taper
    return [{"span": length, "root_chord": root, "tip_chord": tip, "sweep": sweep_fraction * (root - tip), "dihedral": 0.0, "twist": 0.0,
             "ribs": int(min(12, max(3, round(length / ribs_per))))}]


def defaultRows(surface, span):
    """A trapezoid in proportion to the target span: one panel, the half-surface (a fin: its height). The wing has an aspect ratio of 7 and a taper of 0.6, the
    stabiliser a span of 35 % of the wing's, a fin a height of 14 %, a V tail halves of 20 %."""
    if surface == "wing":
        return _trapezoid(span / 2.0, span / 7.0, 0.6, 0.25)
    if surface == "stabiliser":
        stab = 0.35 * span
        return _trapezoid(stab / 2.0, stab / 4.0, 0.7, 0.3, 60.0)
    if surface == "fin":
        height = 0.14 * span
        return _trapezoid(height, height / 1.6, 0.6, 0.4, 60.0)
    if surface == "vtail":
        length = 0.2 * span
        return _trapezoid(length, 2.0 * length / 3.0, 0.7, 0.3, 60.0)
    raise SpecError(translate("AircraftSpec", "unknown surface %s") % surface)


def defaultPoints(span, tail="conventional"):
    """Where the leading edge of the root of each surface is, in proportion to the span, as ``{name: (x, z)}`` (the wing is the origin, the nose in front)."""
    points = {"nose": (-0.3 * span, 0.0), "wing": (0.0, 0.0)}
    if tail == "v":
        points["vtail"] = (0.55 * span, 0.0)
    else:
        points["stabiliser"] = (0.55 * span, 0.0)
        points["fin"] = (0.52 * span, 0.0)
    return points


def rowsOf(spec, surface):
    """The rows of ``surface``: what was read on the plans, or the default trapezoid."""
    rows = spec["planforms"].get(surface)
    return [dict(r) for r in rows] if rows else defaultRows(surface, spec["span"])


def pointsOf(spec):
    """The anchor points of the spec for its tail: what was read on the profile, the default for the rest. When the shape of a surface was read on a plan, the place
    where its root leading edge was clicked there is more exact than a point clicked on another view: a stabiliser or a V tail read on the top plan is put at its distance
    from the wing on that plan (``spec["origins"]``, the clicked root leading edges), a fin read on the profile at its own point."""
    points = defaultPoints(spec["span"], spec["tail"])
    points.update({k: (float(v[0]), float(v[1])) for k, v in spec["points"].items() if k in points})
    origins = spec.get("origins", {})
    wing = origins.get("wing")
    for surface in surfacesOf(spec):
        origin = origins.get(surface)
        if origin is None or surface == "wing":
            continue
        if surface == "fin":
            points["fin"] = (float(origin[0]), float(origin[2]))  # read on the profile: (x, y=0, z)
        elif wing is not None:  # read on the top plan: x behind the wing as seen there; the height stays what the profile gave
            points[surface] = (points["wing"][0] + float(origin[0]) - float(wing[0]), points[surface][1])
    return points


def checkSpec(spec):
    """The problems of ``spec`` as a list of messages (empty: it can be built)."""
    problems = []
    if not str(spec.get("name", "")).strip():
        problems.append(translate("AircraftSpec", "the aircraft needs a name"))
    try:
        span = float(spec["span"])
        if not SPAN_LIMITS[0] <= span <= SPAN_LIMITS[1]:
            problems.append(translate("AircraftSpec", "the span must be between %g and %g mm") % SPAN_LIMITS)
    except (TypeError, ValueError, KeyError):
        problems.append(translate("AircraftSpec", "the span must be a number of mm"))
    if spec.get("tail") not in TAILS:
        problems.append(translate("AircraftSpec", "the tail must be conventional or V"))
        return problems
    if spec["tail"] == "v" and not V_LIMITS[0] <= float(spec.get("vangle", 0)) <= V_LIMITS[1]:
        problems.append(translate("AircraftSpec", "the angle of the V must be between %g and %g degrees") % V_LIMITS)
    fuselage = spec.get("fuselage") or {}
    if fuselage.get("position") not in (None, "high", "mid", "low"):
        problems.append(translate("AircraftSpec", "the wing is high, mid or low on the fuselage"))
    for surface in surfacesOf(spec):
        if not str(spec["profiles"].get(surface, "")).strip():
            problems.append(translate("AircraftSpec", "the %s needs a profile (a NACA code or a .dat file)") % translate("AircraftSpec", LABELS[surface]).lower())
    return problems


def tailPlacement(surface, point, vangle):
    """The placement of the frame of a tail surface whose root leading edge is at ``point`` = ``(x, z)``: a fin points up (a quarter turn about X), a stabiliser
    is only moved, a V tail is turned by the angle of the V."""
    base = FreeCAD.Vector(point[0], 0.0, point[1])
    angle = {"fin": 90.0, "vtail": float(vangle)}.get(surface, 0.0)
    return FreeCAD.Placement(base, FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), angle))


def loadSpec(plane):
    """The spec an aircraft was made with (kept in ``AircraftSpec``), completed with the defaults of what an older spec lacks; None when the aircraft was not made by the
    wizard. ``SpecError`` when the text is not a spec."""
    text = getattr(plane, "AircraftSpec", "") or ""
    if not text.strip():
        return None
    try:
        saved = json.loads(text)
    except ValueError:
        raise SpecError(translate("AircraftSpec", "the spec of %s cannot be read") % plane.Label)
    spec = newSpec()
    for key, value in saved.items():
        if isinstance(value, dict) and isinstance(spec.get(key), dict):
            spec[key].update(value)
        else:
            spec[key] = value
    spec["points"] = {k: tuple(v) for k, v in spec["points"].items()}
    spec["origins"] = {k: tuple(v) for k, v in spec.get("origins", {}).items()}
    return spec


def addMoving(spec, surface, wing):
    """Cut the moving parts the spec asks for on ``surface`` (roadmap 8.6.3): ``spec["moving"]["wing"]`` lists ``aileron`` and ``flap``; a tail
    surface has ``""`` (fixed), its control surface (``elevator``, ``rudder``) or ``allmoving``. Returns the messages for what could not be made."""
    from freecad.AirPlaneDesign.modules.airPlaneStructure import structure as ST

    asked = spec.get("moving", {}).get(surface) or []
    refused = []
    # {"below": [...], "above": [...]}: where the moving part goes beyond the surface (roadmap 8.6.11)
    beyond = {k: v for k, v in (spec.get("extensions", {}).get(surface) or {}).items() if k in ("below", "above")}
    for kind in [asked] if isinstance(asked, str) else asked:
        wing.Document.recompute()  # the ribs the part is cut in
        try:
            ST.addAllMoving(wing) if kind == "allmoving" else ST.addControlSurface(wing, kind, **beyond)
        except ValueError as exc:
            refused.append("%s: %s" % (translate("AircraftSpec", LABELS[surface]), exc))
    return refused


def clearAircraft(doc, plane):
    """Remove the surfaces of ``plane`` (the wing, the tail, their frames, panels, ribs and structure) and keep the rest (its plans). Inside the caller's undo step.
    Returns how many objects were removed."""
    from freecad.AirPlaneDesign.modules.airPlaneWing import wingFrame as WF

    doomed = {}
    for wing in list(plane.Wings or []):
        doomed.update(WF.membersOf(wing))
        frame = WF.frameOf(wing)
        if frame is not None:
            doomed[frame.Name] = frame
    plane.Wings = []
    plane.Group = [o for o in plane.Group if o.Name not in doomed]
    count = 0
    for name in list(doomed):
        if doc.getObject(name) is not None:
            doc.removeObject(name)
            count += 1
    return count


def checkAxis(side, axis):
    """``SpecError`` when the axis of the top view cannot be used."""
    from freecad.AirPlaneDesign.core import fuselage as F

    try:
        F.aboutAxis(side, axis)
    except ValueError as exc:
        raise SpecError(str(exc))


def outlinesOnModel(spec, outlines):
    """The outlines of the fuselage read on the plans, in the frame of the model: both views start at the tip of the nose, which is put where the
    point "nose" is (read on the profile, else in proportion to the span); the top view gives half widths from its ``axis``, when given, else from
    its first point."""
    points = pointsOf(spec)
    nose = (points["nose"][0] - points["wing"][0], points["nose"][1] - points["wing"][1])
    top, bottom, side = (outlines[k] for k in ("top", "bottom", "side"))
    dx, dz = nose[0] - top[0][0], nose[1] - (top[0][1] + bottom[0][1]) / 2.0
    if outlines.get("axis"):
        from freecad.AirPlaneDesign.core import fuselage as F

        side, axis = F.aboutAxis(side, outlines["axis"]), 0.0
    else:
        axis = side[0][1]
    sx = nose[0] - side[0][0]
    return ([(x + dx, z + dz) for x, z in top], [(x + dx, z + dz) for x, z in bottom], [(x + sx, abs(y - axis)) for x, y in side])


def buildFuselage(doc, spec, plane, warnings):
    """The fuselage of a new aircraft, the surfaces placed on it, its formers and stringers: inside the undo step of the aircraft. What cannot
    be made is left out and said in ``warnings``."""
    from freecad.AirPlaneDesign.modules.airPlaneFuselage import assembly
    from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageObject as FO
    from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageStructure as FS

    wanted = spec["fuselage"]
    for old in FO.fuselagesOf(plane):  # regenerating: the fuselage is made again too
        for name in [o.Name for o in FS.formersOf(old) + FS.stringersOf(old) + FO.spinnerObjects(old)] + [old.Name]:
            doc.removeObject(name)
    doc.recompute()  # the ribs give the sizes and the seats
    try:
        if wanted.get("outlines"):
            lines = outlinesOnModel(spec, wanted["outlines"])
            try:  # a station at the back of the spinner
                body = FO.fuselageFromOutlines(doc, plane, *lines, spinner=float(wanted.get("spinner") or 0.0))
            except ValueError:
                body = FO.fuselageFromOutlines(doc, plane, *lines)  # the spinner is refused below, with its reason
        else:
            body = FO.createFuselage(doc, plane)
    except ValueError as exc:
        warnings.append("%s: %s" % (translate("Fuselage", "Fuselage"), exc))
        return None
    if wanted.get("spinner"):
        try:
            FO.setStations(body, spinner=float(wanted["spinner"]), spinner_diameter=float(wanted.get("spinner_diameter") or 0.0))
        except ValueError as exc:
            warnings.append(str(exc))
    try:
        assembly.assemble(plane, wanted.get("position"), True, bool(wanted.get("seats", True)))
    except ValueError as exc:
        warnings.append(str(exc))  # the step goes on: the fuselage stays whole
        FO.setSeats(body, [])
        FO.restore(body)
    if wanted.get("structure"):
        try:
            FS.createStructure(body)
        except ValueError as exc:
            warnings.append("%s: %s" % (translate("Fuselage", "Structure"), exc))
            for name in [o.Name for o in FS.formersOf(body) + FS.stringersOf(body)]:
                doc.removeObject(name)
    return body


def newVersion(doc, spec, source):
    """A second aircraft made from ``spec``, beside ``source``, which is kept as it is and hidden: it gets copies of the plans of ``source``. ONE undo
    step; returns as ``buildAircraft``."""
    from freecad.AirPlaneDesign.modules.airPlanePlane import planeCommand as PLC
    from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI
    from freecad.AirPlaneDesign.undo import undoStep

    problems = checkSpec(spec)
    if problems:
        raise SpecError("; ".join(problems))
    taken = {o.Label for o in doc.Objects}
    base = spec["name"].strip()
    name, number = base, 2
    while name in taken:
        name, number = "%s %d" % (base, number), number + 1
    with undoStep(doc, translate("AircraftSpec", "New version of the aircraft")):
        plane = PLC.createPlane(doc)
        group = PI.plansGroup(doc, create=False, plane=source)
        for image in (list(group.Group) if group is not None else []):
            copy = doc.copyObject(image, False)
            PI.plansGroup(doc, plane=plane).addObject(copy)
            copy.Label = image.Label
        result = buildAircraft(doc, dict(spec, name=name), plane)
        for obj in [source] + list(source.Group):
            obj.Visibility = False
    return result


def buildAircraft(doc, spec, plane=None):
    """Make the aircraft of ``spec`` in ``doc`` as ONE undo step; returns ``{"plane": plane, "surfaces": {surface: wing object}, "warnings": [...]}``
    (``warnings``: the moving parts that could not be cut). ``plane``: an aircraft that
    already exists (the wizard made it to hold the plans) is filled instead of making a new one. ``SpecError`` (nothing built) when the spec is wrong."""
    from freecad.AirPlaneDesign.modules.airPlanePlane import planeCommand as PLC
    from freecad.AirPlaneDesign.modules.airPlaneWing import airPlaneWingWizard as AW
    from freecad.AirPlaneDesign.modules.airPlaneWing import wizardBuild as WB
    from freecad.AirPlaneDesign.undo import undoStep

    problems = checkSpec(spec)
    if problems:
        raise SpecError("; ".join(problems))
    points = pointsOf(spec)
    origin = points["wing"]
    rel = {k: (v[0] - origin[0], v[1] - origin[1]) for k, v in points.items()}
    built, warnings = {}, []
    with undoStep(doc, translate("AircraftSpec", "Aircraft wizard")):
        if plane is not None and plane.Wings:
            clearAircraft(doc, plane)  # regenerating: the surfaces of the first generation go, the plans stay
        plane = plane if plane is not None else PLC.createPlane(doc)
        plane.Label = spec["name"].strip()
        plane.Description = spec.get("description", "")
        for surface in surfacesOf(spec):
            rows = rowsOf(spec, surface)
            try:
                WB.normalizeRows(rows)  # refused here, before anything of this surface is made
            except WB.WizardError as exc:
                raise SpecError("%s: %s" % (translate("AircraftSpec", LABELS[surface]), exc))
            placement = FreeCAD.Placement() if surface == "wing" else tailPlacement(surface, rel[surface], spec.get("vangle", DEFAULT_V_ANGLE))  # every surface has a frame, the wing's is the identity: it sits at the origin
            wing, _warnings = AW.createFromSpec(doc, {"rows": rows, "profile": spec["profiles"][surface].strip(), "planform": None,
                                                      "name": translate("AircraftSpec", LABELS[surface]), "role": ROLE_OF[surface], "placement": placement}, plane)
            built[surface] = wing
            warnings += addMoving(spec, surface, wing)
        tail_end = max([rel[s][0] + rowsOf(spec, s)[0]["root_chord"] for s in surfacesOf(spec) if s != "wing"] + [0.0])
        plane.fuselageLength = max(0.0, tail_end - rel["nose"][0])
        plane.AircraftSpec = json.dumps(spec)
        fuselage = None
        if spec.get("fuselage", {}).get("make"):
            fuselage = buildFuselage(doc, spec, plane, warnings)
    return {"plane": plane, "surfaces": built, "warnings": warnings, "fuselage": fuselage}
