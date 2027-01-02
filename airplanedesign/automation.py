"""Automation facade (roadmap 7.10): stable, versioned functions for scripts, scenarios and AI clients.

* **No Qt, no GUI**: everything here also runs in ``freecadcmd``.
* **Names in, JSON out**: documents and objects are designated by name (strings); every function returns
  a plain ``dict`` that ``json.dumps`` accepts, with ``"ok"`` true or false. A wrong request returns
  ``{"ok": False, "error": "..."}``, it does not raise; nothing is half applied.
* **Stable**: scenarios and skills call only this module, never the internal ones, so that a refactoring
  or the reshaped interface of 0.8.1 does not break them. ``tests/test_automation_contract.py`` pins the
  names, the parameters and the keys of the results; change ``API_VERSION`` when one of them changes.

``model_quantities(plane)`` will join them with the fuselage (0.8.7)."""

API_VERSION = 2

__all__ = ["API_VERSION", "create_wing", "list_panels", "set_rib_thickness", "apply_planform", "check_wing", "wing_quantities", "set_root_incidence", "set_wing_role", "wrap_wing_in_frame", "set_frame_placement", "set_wing_symmetry", "describe_plane", "set_panel_rib_thickness",
           "build_aircraft", "list_structure", "add_spar", "add_key", "add_comb", "add_lightening", "add_control_surface", "add_all_moving", "set_structure",
           "remove_structure", "set_manufacturing", "make_building_tabs", "export_parts",
           "aircraft_spec", "set_panel", "insert_panel", "duplicate_panel", "delete_panel", "set_rib", "duplicate_structure", "move_structure",
           "remove_building_tabs", "create_fuselage", "set_fuselage", "describe_fuselage", "fuselage_from_outlines", "propose_fuselage_outlines", "assemble_aircraft", "create_fuselage_structure", "describe_fuselage_structure", "export_fuselage_parts", "model_quantities", "set_model_data", "export_model_quantities", "list_fuselage_segments", "set_fuselage_segment", "split_fuselage_segment",
           "duplicate_fuselage_segment", "delete_fuselage_segment",
           "duplicate_fuselage_former", "move_fuselage_former", "regenerate_fuselage_formers", "move_fuselage_former_to_wing", "set_fuselage_manufacturing", "reinforce_fuselage_formers", "set_fuselage_building_tabs", "set_fuselage_hatch", "delete_fuselage_hatch",
           "set_fuselage_canopy", "delete_fuselage_canopy", "add_fuselage_former", "set_fuselage_former", "delete_fuselage_former", "set_fuselage_segment_formers", "make_fuselage_segment_former", "add_fuselage_stringer", "set_fuselage_stringer", "delete_fuselage_stringer",
           "station_schedule", "section_coords_mm", "station_point", "station_points"]


def _global_placement(obj):
    from airplanedesign.placement import global_placement

    return global_placement(obj)


def _fail(message):
    return {"ok": False, "error": str(message)}


def _document(name):
    import FreeCAD

    if name:
        doc = FreeCAD.listDocuments().get(name)
        if doc is None:
            raise LookupError("no document named %r" % name)
        return doc
    if FreeCAD.ActiveDocument is None:
        raise LookupError("no active document")
    return FreeCAD.ActiveDocument


def _wing(doc, name):
    obj = doc.getObject(name)
    if obj is None or "WingPanels" not in obj.PropertiesList:
        raise LookupError("%r is not a wing of %s" % (name, doc.Name))
    return obj


def _rib(doc, name):
    obj = doc.getObject(name)
    if obj is None or type(getattr(obj, "Proxy", None)).__name__ != "WingRib":
        raise LookupError("%r is not a rib of %s" % (name, doc.Name))
    return obj


def _frame_of(wing):
    from airplanedesign.modules.airPlaneWing import wingFrame

    return wingFrame.frameOf(wing)


def _invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def create_wing(spec, document=None):
    """Build a wing. ``spec``: ``{"rows": [{"span", "root_chord", "tip_chord", "ribs", ...}, ...],
    "profile": "NACA 2412" (or the path of a .dat), "planform": None | "elliptic" | "elliptic_te" |
    "elliptic_le", "role": None | "wing" | "stabiliser" | "fin", "framed": False | True (a frame of its own)}``; ``document`` is the name of an open document (default: the active one, or a new one
    named ``document`` is created when it is not open and ``spec`` has a ``"new_document"`` true).

    Returns ``{"ok", "document", "wing", "role", "panels": [names], "invalid": [names]}``."""
    try:
        import FreeCAD

        from airplanedesign.modules.airPlaneWing import wizardBuild as WB

        if not isinstance(spec, dict) or not spec.get("rows"):
            return _fail("spec needs a non-empty 'rows' list")
        if document and document not in FreeCAD.listDocuments() and spec.get("new_document"):
            doc = FreeCAD.newDocument(document)
        else:
            doc = _document(document)
        wing = WB.buildWing(doc, spec["rows"], profile=spec.get("profile"), planform=spec.get("planform"), name=spec.get("name"), role=spec.get("role"), frame=bool(spec.get("framed")))
        doc.recompute()
        return {"ok": True, "document": doc.Name, "wing": wing.Name, "role": str(wing.Role), "panels": [p.Name for p in wing.WingPanels], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001 - the facade reports, it does not raise
        return _fail("%s: %s" % (type(exc).__name__, exc))


def list_panels(wing, document=None):
    """The panels of ``wing`` and their ribs: ``{"ok", "wing", "role", "frame" (the name of its App::Part or None),
    "panels": [{"name", "label", "ribs":
    [{"name", "label", "chord", "thickness", "profile", "position" (local, mm), "global_position" (in the model, mm)}]}]}``; a panel of an older format (no ``Ribs``) has an
    empty list and ``"legacy": true``."""
    try:
        doc = _document(document)
        w = _wing(doc, wing)
        panels = []
        for p in w.WingPanels:
            if "Ribs" not in p.PropertiesList:  # a panel of an older format: say so, do not fail
                panels.append({"name": p.Name, "label": p.Label, "ribs": [], "legacy": True})
                continue
            ribs = [{"name": r.Name, "label": r.Label, "chord": round(float(r.Chord), 6), "thickness": round(float(r.Thickness), 6),
                     "profile": r.NacaProfil or str(r.RibProfil), "position": [round(v, 4) for v in r.Placement.Base],
                     "global_position": [round(v, 4) for v in _global_placement(r).Base]} for r in p.Ribs]
            panels.append({"name": p.Name, "label": p.Label, "rib_thickness": round(float(p.RibThickness), 6) if "RibThickness" in p.PropertiesList else 0.0, "ribs": ribs})
        frame = _frame_of(w)
        return {"ok": True, "wing": w.Name, "role": str(w.Role), "symmetric": bool(getattr(w, "Symmetric", True)),
                "frame": frame.Name if frame is not None else None, "panels": panels}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_rib_thickness(rib, mm, scope="rib", side=None, document=None):
    """Give ``rib`` (``scope`` ``rib``: that rib alone, until its panel rebuilds its ribs) or the ribs of its panel (``scope``
    ``panel``: they get the ``RibThickness`` of the panel, and keep it when rebuilt) a thickness of ``mm`` (0 = a plain surface),
    as ONE undo step. **The thickness is set per panel, never for the whole wing**: ``scope`` ``wing`` is refused (use
    ``set_panel_rib_thickness`` on each panel). ``side``: ``+Y`` | ``centered`` | ``-Y`` | None (kept). Returns ``{"ok",
    "changed": [rib names], "invalid": [names]}``."""
    try:
        from airplanedesign.modules.airPlaneRib import ribProfile as RP

        doc = _document(document)
        r = _rib(doc, rib)
        if scope == "wing":
            return _fail("the thickness of the ribs is set per panel, not for the whole wing: use scope \"panel\" or set_panel_rib_thickness")
        if scope not in RP.SCOPES:
            return _fail("scope must be one of %s" % ", ".join(RP.SCOPES))
        spec = RP.specOfRib(r)
        spec["thickness"] = float(mm)
        if side is not None:
            spec["thickness_side"] = side
        changed = RP.apply(r, spec, scope, chord=False)
        doc.recompute()
        return {"ok": True, "changed": [c.Name for c in changed], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def apply_planform(wing, shape, ribs=None, document=None):
    """Redraw the leading / trailing edge of ``wing`` as ``shape`` (``straight``, ``elliptic``,
    ``elliptic_te``, ``elliptic_le``), with ``ribs`` ribs per panel when given. Returns ``{"ok",
    "invalid": [names]}``."""
    try:
        from airplanedesign.modules.airPlaneWing import planform as PF

        doc = _document(document)
        w = _wing(doc, wing)
        if shape not in PF.SHAPES:
            return _fail("shape must be one of %s" % ", ".join(PF.SHAPES))
        PF.applyPlanform(w, shape, ribs)
        doc.recompute()
        return {"ok": True, "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def check_wing(wing, document=None):
    """The problems ``wingRepair.checkWing`` finds: ``{"ok", "problems": [{"property", "message"}], "invalid":
    [names]}`` (``ok`` is true when the check ran; ``problems`` empty means a healthy wing)."""
    try:
        from airplanedesign.modules.airPlaneWing import wingRepair as WR

        doc = _document(document)
        w = _wing(doc, wing)
        return {"ok": True, "problems": [{"property": str(a), "message": str(b)} for a, b in WR.checkWing(w)], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def wing_quantities(wing, symmetric=None, document=None):
    """Planform quantities of ``wing`` (added in 0.8.0, ``API_VERSION`` unchanged: nothing existing moved): ``{"ok",
    "quantities": {"span", "semi_span", "area", "aspect_ratio", "root_chord", "tip_chord", "taper", "mean_chord",
    "mac", "mac_y", "mac_x_le", "symmetric"}}`` in mm and mm2. The wing is a half-surface mirrored when
    ``symmetric``; ``None`` (the default) reads the ``Symmetric`` property of the wing (true unless it is a fin), so the
    span, area and aspect ratio are the TOTAL ones; ``symmetric=False`` gives the modelled half alone. The span is the projected Y (dihedral does not change it) and the chord the length of the rib's chord line (twist is
    not projected: +0.45 % of area for 10 degrees of twist at the tip). Nothing is written in the document. ``"panels"`` (added in
    0.8.6) holds the same panel by panel, root to tip: ``{"name", "label", "span", "area", "taper", "share"}``."""
    try:
        from airplanedesign.modules.airPlaneWing import wingQuantities as WQ

        doc = _document(document)
        w = _wing(doc, wing)
        side = None if symmetric is None else bool(symmetric)
        return {"ok": True, "wing": w.Name, "quantities": WQ.wingQuantities(w, symmetric=side), "panels": WQ.panelQuantities(w, symmetric=side)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_root_incidence(wing, degrees, document=None):
    """Give the root rib of ``wing`` an incidence of ``degrees`` (nose up positive, within +-45), as ONE undo step
    (added in 0.8.0, ``API_VERSION`` unchanged). The twists of the wing are absolute angles: the ribs between the root
    and the tip of the first panel interpolate from this angle to its ``TipTwist``, the next panels are untouched.
    Returns ``{"ok", "wing", "incidence", "invalid": [names]}``."""
    try:
        doc = _document(document)
        w = _wing(doc, wing)
        angle = float(degrees)
        if not -45.0 <= angle <= 45.0:
            return _fail("the incidence must be within +-45 degrees")
        panels = list(w.WingPanels)
        if not panels or "RootIncidence" not in panels[0].PropertiesList:
            return _fail("%s has no panel that can take an incidence" % w.Label)
        doc.openTransaction("Root incidence")
        try:
            panels[0].RootIncidence = angle
        finally:
            doc.commitTransaction()
        doc.recompute()
        return {"ok": True, "wing": w.Name, "incidence": angle, "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_wing_role(wing, role, document=None):
    """Name what the surface is: ``role`` = ``wing`` | ``stabiliser`` | ``fin`` (added in 0.8.0, ``API_VERSION``
    unchanged), as ONE undo step. For now it only names the surface; the geometry does not read it. Returns
    ``{"ok", "wing", "role"}``."""
    try:
        from airplanedesign.modules.airPlaneWing.wingObject import ROLES

        doc = _document(document)
        w = _wing(doc, wing)
        if role not in ROLES:
            return _fail("the role must be one of %s" % ", ".join(ROLES))
        doc.openTransaction("Wing role")
        try:
            w.Role = role
        finally:
            doc.commitTransaction()
        doc.recompute()
        return {"ok": True, "wing": w.Name, "role": str(w.Role)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def wrap_wing_in_frame(wing, document=None):
    """Put ``wing`` and everything that belongs to it in a container (an ``App::Part``) of its own, as ONE undo step
    (added in 0.8.0, ``API_VERSION`` unchanged). Nothing moves. A wing that cannot be framed (an older format, shared
    objects, already in another container) is refused with the reason and left as it is. Returns ``{"ok", "wing",
    "frame", "members", "invalid": [names]}``."""
    try:
        from airplanedesign.modules.airPlaneWing import wingFrame

        doc = _document(document)
        w = _wing(doc, wing)
        part = wingFrame.wrapWing(w)
        return {"ok": True, "wing": w.Name, "frame": part.Name, "members": len(part.Group), "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_frame_placement(wing, position=(0.0, 0.0, 0.0), axis=(0.0, 0.0, 1.0), angle=0.0, document=None):
    """Move and rotate the frame of ``wing``: ``position`` (x, y, z in mm), then a rotation of ``angle`` degrees about
    ``axis`` (added in 0.8.0, ``API_VERSION`` unchanged), as ONE undo step. The wing must be in a frame
    (``wrap_wing_in_frame``). Returns ``{"ok", "frame", "position", "axis", "angle"}``."""
    try:
        import FreeCAD

        from airplanedesign.modules.airPlaneWing import wingFrame

        doc = _document(document)
        w = _wing(doc, wing)
        part = wingFrame.frameOf(w)
        if part is None:
            return _fail("%s has no frame: use wrap_wing_in_frame first" % w.Label)
        pos = [float(v) for v in position]
        ax = [float(v) for v in axis]
        if len(pos) != 3 or len(ax) != 3 or not any(ax):
            return _fail("position and axis need three numbers each, the axis not null")
        doc.openTransaction("Wing frame placement")
        try:
            part.Placement = FreeCAD.Placement(FreeCAD.Vector(*pos), FreeCAD.Rotation(FreeCAD.Vector(*ax), float(angle)))
        finally:
            doc.commitTransaction()
        doc.recompute()
        return {"ok": True, "frame": part.Name, "position": pos, "axis": ax, "angle": float(angle), "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_wing_symmetry(wing, symmetric, show_mirror=None, document=None):
    """Say whether ``wing`` is the modelled half and its mirror image (``symmetric``: true for a wing or a stabiliser,
    false for a fin) and, when ``show_mirror`` is given, whether the mirror image is shown as the shape of the wing
    (computed, never stored), as ONE undo step (added in 0.8.0, ``API_VERSION`` unchanged). Returns ``{"ok", "wing",
    "symmetric", "show_mirror", "invalid": [names]}``."""
    try:
        doc = _document(document)
        w = _wing(doc, wing)
        if "Symmetric" not in w.PropertiesList:
            return _fail("%s has no symmetry property (reopen the document)" % w.Label)
        doc.openTransaction("Wing symmetry")
        try:
            w.Symmetric = bool(symmetric)
            if show_mirror is not None:
                w.ShowMirror = bool(show_mirror)
        finally:
            doc.commitTransaction()
        doc.recompute()
        return {"ok": True, "wing": w.Name, "symmetric": bool(w.Symmetric), "show_mirror": bool(w.ShowMirror), "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def describe_plane(plane, document=None):
    """What a ``Plane`` (the aircraft) holds, read only (added in 0.8.0, ``API_VERSION`` unchanged): ``{"ok", "plane",
    "wings": [{"name", "label", "role", "symmetric", "frame"}], "fuselage": {"length", "height", "width"} (mm, 0 = not
    given), "three_views_file", "group": [names]}``. The fuselage dimensions are reference values kept for the fuselage of
    0.8.7 (decision of roadmap 8.0.5: ``docs/DECISION_8.0.5_PLANE_DATA.md``); nothing reads them yet."""
    try:
        doc = _document(document)
        obj = doc.getObject(plane)
        if obj is None or type(getattr(obj, "Proxy", None)).__name__ != "Plane":
            raise LookupError("%r is not a plane of %s" % (plane, doc.Name))
        wings = []
        for w in obj.Wings:
            frame = _frame_of(w)
            wings.append({"name": w.Name, "label": w.Label, "role": str(getattr(w, "Role", "wing")), "symmetric": bool(getattr(w, "Symmetric", True)),
                          "frame": frame.Name if frame is not None else None})
        return {"ok": True, "plane": obj.Name, "wings": wings,
                "fuselage": {"length": float(obj.fuselageLength), "height": float(obj.fuselageHeight), "width": float(obj.fuselageWidth)},
                "three_views_file": str(obj.getPropertyByName("_3viewsFile") or ""), "group": [o.Name for o in obj.Group],
                "fuselage_objects": [o.Name for o in obj.Group if type(getattr(o, "Proxy", None)).__name__ == "Fuselage"]}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_panel_rib_thickness(panel, mm, document=None):
    """Set the thickness of the ribs of ONE panel (``RibThickness``: its ribs get it and keep it when they are rebuilt; the
    junction rib shared with the previous panel keeps the thickness of that panel), as ONE undo step (added in 0.8.0,
    ``API_VERSION`` unchanged). Returns ``{"ok", "panel", "rib_thickness", "changed": [rib names], "invalid": [names]}``."""
    try:
        doc = _document(document)
        p = doc.getObject(panel)
        if p is None or type(getattr(p, "Proxy", None)).__name__ != "WingPanel" or "RibThickness" not in p.PropertiesList:
            raise LookupError("%r is not a panel of %s that has a rib thickness" % (panel, doc.Name))
        value = float(mm)
        if not 0.0 <= value <= 50.0:
            return _fail("the thickness of the ribs must be between 0 and 50 mm")
        before = {r.Name: float(r.Thickness) for r in p.Proxy.ownedRibs(p)}
        doc.openTransaction("Rib thickness per panel")
        try:
            p.RibThickness = value
        finally:
            doc.commitTransaction()
        p.Proxy._applyRibThickness(p)  # also when the panel already had that value and a rib did not
        doc.recompute()
        changed = [r.Name for r in p.Proxy.ownedRibs(p) if abs(before.get(r.Name, 0.0) - value) > 1e-9]
        return {"ok": True, "panel": p.Name, "rib_thickness": value, "changed": changed, "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


# ---------------------------------------------------------------------- aircraft, structure, manufacturing (0.8.4 and 0.8.6)
def _element(doc, wing, name):
    from airplanedesign.modules.airPlaneStructure import structure as ST

    found = next((e for e in ST.elements(wing) if e.Name == name), None)
    if found is None:
        raise LookupError("%r is not a structure element of %s" % (name, wing.Label))
    return found


def _options(options, allowed):
    options = dict(options or {})
    unknown = sorted(set(options) - set(allowed))
    if unknown:
        raise ValueError("unknown option(s) %s; known: %s" % (", ".join(unknown), ", ".join(allowed)))
    return options


def _add(wing, document, label, adder, options, allowed):
    """Add a structure element with ``adder(wing, **options)`` as one undo step."""
    try:
        from airplanedesign.modules.airPlaneStructure import structure as ST
        from airplanedesign.undo import undoStep

        doc = _document(document)
        w = _wing(doc, wing)
        options = _options(options, allowed)
        with undoStep(doc, label):
            definition = adder(ST, w, options)
        return {"ok": True, "wing": w.Name, "element": definition.Name, "bodies": [b.Name for b in ST.bodiesOf(w, definition)], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001 - the facade reports, it does not raise
        return _fail(exc)


def build_aircraft(spec, plane=None, document=None, new_version=False):
    """Make an aircraft, or make again the one of ``plane`` (the name of a ``Plane`` the wizard made; its plans stay), as ONE undo step. With
    ``new_version``, ``plane`` is kept (hidden) and another aircraft is made from its spec, with copies of its plans.
    ``spec``: what differs from the defaults (from the spec the aircraft keeps, when ``plane`` is given): ``{"name", "span" (mm), "tail": "conventional" | "v", "vangle", "profiles": {surface: code},
    "planforms": {surface: rows}, "points", "moving": {"wing": ["aileron", "flap"], "stabiliser": "" | "elevator" | "allmoving",
    "fin": "" | "rudder" | "allmoving", "vtail": "" | "elevator" | "allmoving"}, "fuselage": {"make" (False), "position": "high" | "mid" | "low" (the
    wing on it), "seats" (True), "structure" (formers and stringers, True), "outlines": {"top": [[x, z]], "bottom": [[x, z]], "side": [[x, y]], "axis": [[x, y], [x, y]] (optional)}
    (mm, each from the tip of the nose to the tail; y from the axis; default: a plain fuselage)}}``. A ``document`` that is not open is created when
    ``spec`` has ``"new_document"`` true. Returns ``{"ok", "document", "plane", "surfaces": {surface: wing name}, "warnings" (the moving
    parts that could not be cut, or what of the fuselage could not be made), "fuselage": name or None, "invalid": [names]}``."""
    try:
        import FreeCAD

        from airplanedesign.modules.airPlaneAircraft import aircraftSpec as AS

        if not isinstance(spec, dict):
            return _fail("spec must be a dict")
        given = dict(spec)
        new_document = given.pop("new_document", False)
        _options(given, list(AS.newSpec()) + ["origins", "alignment"])
        if document and document not in FreeCAD.listDocuments() and new_document:
            doc = FreeCAD.newDocument(document)
        else:
            doc = _document(document)
        target = None if plane is None else _plane(doc, plane)
        full = AS.newSpec() if target is None else AS.loadSpec(target)
        if full is None:
            return _fail("%s was not made by the aircraft wizard: it keeps no spec" % target.Label)
        for key, value in given.items():
            if isinstance(value, dict) and isinstance(full.get(key), dict):
                full[key].update(value)
            else:
                full[key] = value
        if new_version and target is None:
            return _fail("new_version needs the plane to start from")
        built = AS.newVersion(doc, full, target) if new_version else AS.buildAircraft(doc, full, target)
        doc.recompute()
        return {"ok": True, "document": doc.Name, "plane": built["plane"].Name, "surfaces": {k: w.Name for k, w in built["surfaces"].items()},
                "warnings": [str(w) for w in built["warnings"]], "fuselage": built["fuselage"].Name if built["fuselage"] else None, "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def _plane(doc, name):
    obj = doc.getObject(name)
    if obj is None or type(getattr(obj, "Proxy", None)).__name__ != "Plane":
        raise LookupError("%r is not a plane of %s" % (name, doc.Name))
    return obj


def aircraft_spec(plane, document=None):
    """The spec ``plane`` was made with, read only: ``{"ok", "plane", "spec"}`` (``spec`` is None for a plane the wizard did not make).
    It is what ``build_aircraft(spec, plane)`` starts from."""
    try:
        import json

        from airplanedesign.modules.airPlaneAircraft import aircraftSpec as AS

        doc = _document(document)
        obj = _plane(doc, plane)
        spec = AS.loadSpec(obj)
        return {"ok": True, "plane": obj.Name, "spec": None if spec is None else json.loads(json.dumps(spec))}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def list_structure(wing, document=None):
    """The structure elements of ``wing`` in their order, read only: ``{"ok", "wing", "elements": [{"name", "label", "type" (WingSpar,
    WingKey, WingComb, WingLightening, ControlSurface), "properties": {name: value}, "bodies": [names]}]}``. The properties are the
    ones ``set_structure`` can write."""
    try:
        from airplanedesign.modules.airPlaneStructure import structure as ST

        doc = _document(document)
        w = _wing(doc, wing)
        out = [{"name": e.Name, "label": e.Label, "type": type(e.Proxy).__name__, "properties": _settings(e), "bodies": [b.Name for b in ST.bodiesOf(w, e)]}
               for e in ST.elements(w)]
        return {"ok": True, "wing": w.Name, "elements": out}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def _settings(element):
    """The properties of ``element`` that are its settings, as JSON values (no link, nothing hidden)."""
    out = {}
    for name in element.PropertiesList:
        if element.getGroupOfProperty(name) in ("", "Base") or "Link" in element.getTypeIdOfProperty(name) or "Hidden" in element.getEditorMode(name):
            continue
        value = getattr(element, name)
        value = getattr(value, "Value", value)
        if isinstance(value, (list, tuple)):
            value = [list(v) if hasattr(v, "x") else v for v in value]
        if isinstance(value, (bool, int, float, str, list)):
            out[name] = value
    return out


def add_spar(wing, options=None, document=None):
    """Add a spar, as ONE undo step. ``options``: ``kind`` ("strip" | "tube"), ``y_start``, ``y_end``, ``start_chord``, ``end_chord`` (%),
    ``width``, ``height``, ``wall``, ``clearance`` (mm), ``z_mode``, ``z_offset``, ``orientation``. Returns ``{"ok", "wing", "element",
    "bodies", "invalid"}``."""
    return _add(wing, document, "Add spar", lambda ST, w, o: ST.addSpar(w, o.pop("kind", "strip"), **o), options,
                ("kind", "y_start", "y_end", "start_chord", "end_chord", "width", "height", "wall", "clearance", "z_mode", "z_offset", "orientation"))


def add_key(wing, options=None, document=None):
    """Add a wing key at the root, as ONE undo step. ``options``: ``chord_position`` (%), ``diameter``, ``length``, ``sleeve_length``,
    ``sleeve_diameter``, ``clearance`` (mm), ``orientation``. Answer as ``add_spar``."""
    return _add(wing, document, "Add wing key", lambda ST, w, o: ST.addKey(w, **o), options,
                ("chord_position", "diameter", "length", "sleeve_length", "sleeve_diameter", "clearance", "orientation"))


def add_comb(wing, options=None, document=None):
    """Add a comb, as ONE undo step. ``options``: ``y_start``, ``y_end``, ``chord`` (%), ``width``, ``slot_width``, ``slot_depth``,
    ``side``, ``clearance``, ``slot_offset``, ``orientation`` ("chord" | "perpendicular" | "leading_edge" | "trailing_edge").
    Answer as ``add_spar``."""
    return _add(wing, document, "Add comb", lambda ST, w, o: ST.addComb(w, **o), options,
                ("y_start", "y_end", "chord", "width", "slot_width", "slot_depth", "side", "clearance", "slot_offset", "orientation"))


def add_lightening(wing, options=None, document=None):
    """Add lightening holes in the ribs, as ONE undo step. ``options``: ``y_start``, ``y_end``, ``chord_from``, ``chord_to`` (%),
    ``count``, ``shape``, ``height_fraction``, ``corner_radius``, ``min_material``. Answer as ``add_spar`` (no body)."""
    return _add(wing, document, "Add lightening", lambda ST, w, o: ST.addLightening(w, **o), options,
                ("y_start", "y_end", "chord_from", "chord_to", "count", "shape", "height_fraction", "corner_radius", "min_material"))


def add_control_surface(wing, kind="aileron", options=None, document=None):
    """Cut a control surface (``kind``: "aileron", "flap", "elevator", "rudder") out of ``wing``, as ONE undo step. ``options``:
    ``y_start``, ``y_end`` (mm), ``start_chord``, ``end_chord`` (hinge, % of the chord), ``gap`` (mm), and ``below`` / ``above``: the
    outline of the part that goes beyond the root / the tip, ``[[distance, front, rear], ...]`` in mm, front and rear measured from the
    hinge line (front negative: a balance horn). Answer as ``add_spar``."""
    return _add(wing, document, "Add %s" % kind, lambda ST, w, o: ST.addControlSurface(w, kind, **o), options,
                ("y_start", "y_end", "start_chord", "end_chord", "gap", "below", "above"))


def add_all_moving(wing, options=None, document=None):
    """Make a stabiliser or a fin move as a whole (a pivot rod), as ONE undo step. ``options``: ``chord_position`` (%), ``diameter``
    (mm). Answer as ``add_spar``."""
    return _add(wing, document, "All-moving surface", lambda ST, w, o: ST.addAllMoving(w, **o), options, ("chord_position", "diameter"))


def set_structure(wing, element, values, document=None):
    """Write settings of a structure element (``values``: ``{property: value}``, the names ``list_structure`` gives), as ONE undo
    step; a refused value changes nothing. Returns ``{"ok", "wing", "element", "properties", "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneStructure import structure as ST
        from airplanedesign.undo import undoStep

        doc = _document(document)
        w = _wing(doc, wing)
        e = _element(doc, w, element)
        if not values:
            return _fail("values is empty")
        values = _options(values, list(_settings(e)))
        for name, value in values.items():
            if e.getTypeIdOfProperty(name) == "App::PropertyVectorList":
                import FreeCAD

                check = getattr(e.Proxy, "checkValue", None)
                if check is not None:
                    check(e, name, value)
                values[name] = [FreeCAD.Vector(*[float(x) for x in v]) for v in value]
        with undoStep(doc, "Edit %s" % e.Label):
            for name, value in values.items():
                setattr(e, name, value)
            ST.syncWing(w)  # the ribs it covers now
        return {"ok": True, "wing": w.Name, "element": e.Name, "properties": _settings(e), "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def remove_structure(wing, element, document=None):
    """Remove a structure element and its solids, as ONE undo step. Returns ``{"ok", "wing", "removed", "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneStructure import structure as ST
        from airplanedesign.undo import undoStep

        doc = _document(document)
        w = _wing(doc, wing)
        e = _element(doc, w, element)
        with undoStep(doc, "Remove %s" % e.Label):
            ST.remove(w, e)
        return {"ok": True, "wing": w.Name, "removed": element, "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_manufacturing(wing, method=None, settings=None, export_folder=None, document=None):
    """How ``wing`` is made, as ONE undo step: ``method`` ("none" | "traditional" | "print3d" | "hotwire", None: kept), ``settings``
    (``{property: value}`` of that method), ``export_folder`` ("" for beside the document, None: kept). The building tabs, when made,
    follow their settings. Returns ``{"ok", "wing", "method", "settings", "export_folder"}``."""
    try:
        from airplanedesign.modules.airPlaneManufacturing import buildingTabs as BT
        from airplanedesign.modules.airPlaneManufacturing import manufacturing as MF
        from airplanedesign.undo import undoStep

        doc = _document(document)
        w = _wing(doc, wing)
        chosen = MF.method(w) if method is None else method
        if chosen not in MF.METHODS:
            return _fail("the method must be one of %s" % ", ".join(MF.METHODS))
        names = [s[0] for s in MF.SETTINGS.get(chosen, ())]
        values = _options(settings, names)
        with undoStep(doc, "Manufacturing"):
            MF.setMethod(w, chosen)
            for name, value in values.items():
                setattr(w, name, value)
            if export_folder is not None:
                MF.setExportFolder(w, export_folder)
            tabs = BT.tabsOf(w)
            if tabs is not None and values:
                tabs.touch()
        return {"ok": True, "wing": w.Name, "method": MF.method(w), "export_folder": str(getattr(w, "ExportFolder", "")),
                "settings": {n: getattr(getattr(w, n), "Value", getattr(w, n)) for n in names if n in w.PropertiesList}}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def make_building_tabs(wing, document=None):
    """Make, or make again, the building tabs of ``wing`` (traditional build), as ONE undo step. Returns ``{"ok", "wing", "object",
    "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneManufacturing import buildingTabs as BT

        doc = _document(document)
        w = _wing(doc, wing)
        obj = BT.makeTabs(w)
        return {"ok": True, "wing": w.Name, "object": obj.Name, "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def export_parts(wing, document=None):
    """Write the DXF files and the cut list of ``wing`` (traditional build) in its export folder. Returns ``{"ok", "wing", "folder",
    "files": [paths]}``."""
    try:
        from airplanedesign.modules.airPlaneManufacturing import exportParts as EX
        from airplanedesign.modules.airPlaneManufacturing import manufacturing as MF

        doc = _document(document)
        w = _wing(doc, wing)
        files = EX.exportParts(w)
        return {"ok": True, "wing": w.Name, "folder": MF.exportFolder(w), "files": files}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


# ------------------------------------------------------------------------------------------- panels and ribs (0.8.1)
def _panel(wing, name):
    found = next((p for p in wing.WingPanels if p.Name == name), None)
    if found is None:
        raise LookupError("%r is not a panel of %s" % (name, wing.Label))
    return found


def set_panel(wing, panel, values, whole=False, document=None):
    """Edit a panel as the Wing panel does, as ONE undo step; a refused value changes nothing. ``values``: ``{field: value}`` among
    ``root_chord`` (first panel only), ``tip_chord``, ``span``, ``sweep``, ``dihedral`` (mm), ``twist`` (degrees, at the tip), ``ribs``
    (intermediate ribs), ``thickness`` (mm), ``profile`` (NACA code). ``whole``: give them to every panel. Returns ``{"ok", "wing",
    "changed": [panel names], "geometry": {numbers of ``panel``}, "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneWing import panelEdit as PE
        from airplanedesign.undo import undoStep

        doc = _document(document)
        w = _wing(doc, wing)
        p = _panel(w, panel)
        if not values:
            return _fail("values is empty")
        values = _options(values, PE.FIELDS)
        changed = []
        with undoStep(doc, "Edit a panel"):
            for field, value in values.items():
                changed += [c.Name for c in PE.setField(w, p, field, value, whole=bool(whole))]
        return {"ok": True, "wing": w.Name, "changed": sorted(set(changed)), "geometry": PE.geometryOf(w, p), "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def insert_panel(panel, fraction=0.5, document=None):
    """Cut ``panel`` in two at ``fraction`` of its span (the wing keeps its shape), as ONE undo step. Returns ``{"ok", "wing", "panel"
    (the new one), "panels": [names], "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneWing import panelSplit as PS
        from airplanedesign.modules.airPlaneWing import wingFrame

        doc = _document(document)
        p = doc.getObject(panel)
        if p is None or type(getattr(p, "Proxy", None)).__name__ != "WingPanel":
            raise LookupError("%r is not a panel of %s" % (panel, doc.Name))
        w = wingFrame.wingOfPanel(p)
        new = PS.insertPanel(p, float(fraction))
        doc.recompute()
        return {"ok": True, "wing": w.Name, "panel": new.Name, "panels": [q.Name for q in w.WingPanels], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def duplicate_panel(wing, panel, document=None):
    """Add at the tip a panel with the numbers of ``panel``, as ONE undo step. Answer as ``insert_panel``."""
    try:
        from airplanedesign.modules.airPlaneWing import panelEdit as PE

        doc = _document(document)
        w = _wing(doc, wing)
        new = PE.duplicatePanel(w, _panel(w, panel))
        return {"ok": True, "wing": w.Name, "panel": new.Name, "panels": [q.Name for q in w.WingPanels], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def delete_panel(wing, panel, document=None):
    """Remove ``panel`` (the next one absorbs its span; a wing keeps at least one), as ONE undo step. Returns ``{"ok", "wing", "panel"
    (the one now in its place), "panels": [names], "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneWing import panelEdit as PE

        doc = _document(document)
        w = _wing(doc, wing)
        heir = PE.deletePanel(w, _panel(w, panel))
        return {"ok": True, "wing": w.Name, "panel": heir.Name, "panels": [q.Name for q in w.WingPanels], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_rib(rib, values, scope="rib", document=None):
    """Change the profile or the chord of ``rib``, as ONE undo step. ``values``: ``{"naca": code}`` or ``{"dat": path}``, ``points``,
    ``finite_te``, ``use_spline``, ``split_spline``, and ``chord`` (only for a rib no panel owns). ``scope``: ``rib`` | ``panel`` |
    ``wing``. The thickness has its own function, ``set_rib_thickness``. Returns ``{"ok", "changed": [rib names], "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneRib import ribProfile as RP

        doc = _document(document)
        r = _rib(doc, rib)
        if scope not in RP.SCOPES:
            return _fail("scope must be one of %s" % ", ".join(RP.SCOPES))
        values = _options(values, ("naca", "dat", "points", "finite_te", "use_spline", "split_spline", "chord"))
        if not values or ("naca" in values and "dat" in values):
            return _fail("give values, with a NACA code or a .dat file, not both")
        if "chord" in values and (scope != "rib" or RP.generated(r)):
            return _fail("the chord of this rib follows its panel: use set_panel")
        spec = RP.specOfRib(r)
        spec.update(values)
        if "naca" in values or "dat" in values:
            spec["source"] = "naca" if "naca" in values else "dat"
        changed = RP.apply(r, spec, scope, chord="chord" in values)
        doc.recompute()
        return {"ok": True, "changed": [c.Name for c in changed], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


# ------------------------------------------------------------------------------------------- structure and tabs (0.8.6)
def duplicate_structure(wing, element, document=None):
    """A second element with the settings of ``element``, as ONE undo step (a copied control surface goes to the free part of the
    span). Answer as ``add_spar``."""
    return _add(wing, document, "Duplicate a structure element", lambda ST, w, o: ST.duplicate(w, _element(w.Document, w, element)), None, ())


def move_structure(wing, element, offset, document=None):
    """Move ``element`` by ``offset`` places in the list of the structure (-1: up, 1: down), as ONE undo step. Returns ``{"ok",
    "wing", "elements": [names in their new order], "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneStructure import structure as ST
        from airplanedesign.undo import undoStep

        doc = _document(document)
        w = _wing(doc, wing)
        e = _element(doc, w, element)
        items = list(ST.elements(w))
        target = items.index(e) + int(offset)
        if not 0 <= target < len(items):
            return _fail("%s cannot move by %s: it is at place %d of %d" % (e.Label, offset, items.index(e) + 1, len(items)))
        if target != items.index(e):
            step = 1 if target > items.index(e) else -1
            with undoStep(doc, "Move %s" % e.Label):
                for i in range(items.index(e) + step, target + step, step):
                    ST.move(w, e, items[i])
        return {"ok": True, "wing": w.Name, "elements": [x.Name for x in ST.elements(w)], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def remove_building_tabs(wing, document=None):
    """Remove the building tabs of ``wing``, as ONE undo step. Returns ``{"ok", "wing", "removed" (false when there were none)}``."""
    try:
        from airplanedesign.modules.airPlaneManufacturing import buildingTabs as BT

        doc = _document(document)
        w = _wing(doc, wing)
        there = BT.tabsOf(w) is not None
        BT.removeTabs(w)
        return {"ok": True, "wing": w.Name, "removed": there}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def _fuselage(doc, name):
    obj = doc.getObject(name)
    if obj is None or type(getattr(obj, "Proxy", None)).__name__ != "Fuselage":
        raise LookupError("%r is not a fuselage of %s" % (name, doc.Name))
    return obj


def create_fuselage(plane=None, options=None, document=None):
    """Make the fuselage of ``plane`` (the aircraft; None: a fuselage of its own), as ONE undo step. ``options``: ``stations`` (a list of
    ``{"x", "width", "height", "z", "shape", "corner_radius", "outline"}``: ``x`` and ``width`` needed, mm, ``x`` from the nose aft; shape "round",
    "ellipse", "rectangle" or "outline" with ``outline`` = [[y, z], ...] in a box of -0.5 to 0.5; 0 x 0 at an end = a point) or else ``length``,
    ``width``, ``height`` of a plain one (default: the reference dimensions of the plane, else from the span), ``ruled`` (straight between the
    stations), ``position`` (the nose, [x, y, z]), ``spinner`` (mm taken off the nose for the propeller spinner, an object of its own; 0:
    none), ``spinner_diameter`` (of the back of the spinner, mm; 0: that of the fuselage there). Returns as ``describe_fuselage``."""
    try:
        from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO

        doc = _document(document)
        options = _options(options, ("stations", "ruled", "length", "width", "height", "position", "spinner", "spinner_diameter"))
        obj = FO.createFuselage(doc, _plane(doc, plane) if plane else None, **options)
        return describe_fuselage(obj.Name, doc.Name)
    except Exception as exc:  # noqa: BLE001 - the facade reports, it does not raise
        return _fail(exc)


def set_fuselage(fuselage, values, document=None):
    """Change a fuselage as ONE undo step: ``values`` = ``stations`` (the whole list, as for ``create_fuselage``), ``ruled``, ``position``,
    ``spinner``, ``spinner_diameter``. Refused with nothing changed. Returns as ``describe_fuselage``."""
    try:
        from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO

        doc = _document(document)
        obj = _fuselage(doc, fuselage)
        FO.setStations(obj, **_options(values, ("stations", "ruled", "position", "spinner", "spinner_diameter")))
        return describe_fuselage(obj.Name, doc.Name)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def describe_fuselage(fuselage, document=None):
    """A fuselage, read only: ``{"ok", "fuselage", "stations", "ruled", "seats" (the surfaces whose seats are cut), "position", "spinner" (mm), "length" (mm), "volume" (mm3), "wetted_area" (mm2, without
    the flat ends), "invalid": [names]}``."""
    try:
        from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO

        doc = _document(document)
        obj = _fuselage(doc, fuselage)
        return {"ok": True, "fuselage": obj.Name, "stations": FO.stationsOf(obj), "ruled": bool(obj.Ruled), "seats": [w.Name for w in FO.seatedSurfaces(obj)], "spinner": FO.spinnerOf(obj), "spinner_diameter": FO.spinnerDiameterOf(obj), "position": [float(v) for v in obj.Placement.Base],
                "length": float(obj.FuselageLength), "volume": float(obj.FuselageVolume.Value), "wetted_area": float(obj.WettedArea.Value), "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def fuselage_from_outlines(top, bottom, side, plane=None, stations=10, document=None, axis=None, spinner=None):
    """The fuselage of ``plane`` (made when missing) from its outlines, mm in the model: ``top`` and ``bottom`` = [[x, z], ...] of the profile,
    ``side`` = [[x, half width], ...] of the top view, each from the nose to the tail; at most ``stations`` stations, put where the shape bends
    most. With ``axis`` = [[x, y], [x, y]], the ends of the axis of the aircraft on the top view (nose first), ``side`` is [[x, y], ...] as read
    there and the widths are measured from that axis. ``spinner``: the length of the propeller spinner, mm (None: as it is). ONE undo step. Returns as ``describe_fuselage``."""
    try:
        from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO

        doc = _document(document)
        if axis is not None:
            from airplanedesign.core import fuselage as F

            side = F.aboutAxis(side, axis)
        obj = FO.fuselageFromOutlines(doc, _plane(doc, plane) if plane else None, top, bottom, side, stations, spinner=spinner)
        return describe_fuselage(obj.Name, doc.Name)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def propose_fuselage_outlines(plane, ends, count=10, document=None, spinner=0.0):
    """Find the outlines of the fuselage on the plans of ``plane`` (read only): ``ends`` = four points [x, y, z] of the model, the nose and the tail
    on the profile then on the top view. Returns ``{"ok", "top", "bottom", "side", "axis"}``, ready for ``fuselage_from_outlines``: a proposal,
    to be checked (a canopy or a fairing can be taken for the fuselage). ``spinner``: the length of the propeller spinner, mm."""
    try:
        import FreeCAD

        from airplanedesign.modules.airPlaneFuselage import fuselageTrace as FT
        from airplanedesign.modules.airPlanePlans import planImages as PI

        doc = _document(document)
        found = PI.plans(doc, _plane(doc, plane))
        if "front" not in found or "top" not in found:
            raise ValueError("the aircraft needs a profile and a top plan")
        points = FT.proposedPoints(found["front"], found["top"], [FreeCAD.Vector(*[float(v) for v in p]) for p in ends], int(count), float(spinner))
        n = int(count)
        return {"ok": True, "top": [[p.x, p.z] for p in points[:n]], "bottom": [[p.x, p.z] for p in points[n:2 * n]],
                "axis": [[p.x, p.y] for p in points[2 * n:2 * n + 2]], "side": [[p.x, p.y] for p in points[2 * n + 2:]]}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def assemble_aircraft(plane, wing_position=None, tail=False, seats=True, document=None):
    """Place the surfaces of ``plane`` on its fuselage, as ONE undo step: ``wing_position`` None (as it is), "high", "mid" or "low"; ``tail``:
    rest the fin on the fuselage and bring back a stabiliser floating clear of it; ``seats``: cut in the fuselage what the wing and the tail take
    (False: whole again). Returns ``{"ok", "plane", "fuselage", "moved": {wing: mm up}, "seats": [wings], "invalid": [names]}``."""
    try:
        from airplanedesign.modules.airPlaneFuselage import assembly

        doc = _document(document)
        done = assembly.assemble(_plane(doc, plane), wing_position, bool(tail), bool(seats))
        return {"ok": True, "plane": plane, "fuselage": done["fuselage"].Name, "moved": done["moved"], "seats": done["seats"], "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def _fuselage_part(doc, name, kind):
    obj = doc.getObject(name)
    if obj is None or type(getattr(obj, "Proxy", None)).__name__ != kind:
        raise LookupError("%r is not a fuselage %s of %s" % (name, kind[len("Fuselage"):].lower(), doc.Name))
    return obj


def _structure_change(document, change):
    """Run ``change(FS, doc)`` (it returns the fuselage) and describe its structure."""
    try:
        from airplanedesign.modules.airPlaneFuselage import fuselageStructure as FS

        doc = _document(document)
        return describe_fuselage_structure(change(FS, doc).Name, doc.Name)
    except Exception as exc:  # noqa: BLE001 - the facade reports, it does not raise
        return _fail(exc)


def create_fuselage_structure(fuselage, options=None, document=None):
    """The formers and stringers of a fuselage, objects of their own under it, as ONE undo step. ``options``: ``motor`` (position of the motor
    former from the nose, mm), ``motor_thickness`` (4), ``formers`` (positions, or ``[position, thickness]``, thickness 3; default: at the wing
    and where the shape changes), ``stringers`` (a list, each as the values of ``add_fuselage_stringer``; default: two flexible 5 x 5 at 45 and
    -45 degrees, both sides), ``lightening`` ("opening"), ``fit_ends`` (False: a first or last former that is not between the nose and the
    tail is refused; True: it is moved inside). Returns as ``describe_fuselage_structure``."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.createStructure(body, **_options(options, ("motor", "motor_thickness", "formers", "stringers", "lightening", "fit_ends")))
        return body

    return _structure_change(document, change)


def regenerate_fuselage_formers(fuselage, lightening="opening", document=None):
    """Delete every former and make them again at the default places, as ONE undo step: their settings are lost (the building tabs apart);
    the stringers, the hatch and the canopy stay. Returns as ``describe_fuselage_structure``."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.regenerateFormers(body, lightening)
        return body

    return _structure_change(document, change)


def move_fuselage_former_to_wing(former, edge, document=None):
    """Put a former on the ``edge`` ("leading" or "trailing") of the root of the wing, as ONE undo step."""
    def change(FS, doc):
        obj = _fuselage_part(doc, former, "FuselageFormer")
        body = obj.Fuselage
        FS.moveFormerToWing(obj, edge)
        return body

    return _structure_change(document, change)


def set_fuselage_manufacturing(fuselage, method=None, folder=None, document=None):
    """How the fuselage is built ("traditional"; "print3d" and "hotwire" are only kept, their files come later) and the folder of its files
    (""; beside the document), as ONE undo step. Returns as ``describe_fuselage_structure``."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.setManufacturing(body, method, folder)
        return body

    return _structure_change(document, change)


def describe_fuselage_structure(fuselage, document=None):
    """The structure of a fuselage, read only: ``{"ok", "fuselage", "manufacturing": {"method", "folder"}, "formers": [{"name","label", "x", "thickness", "lightening", "border",
    "bar_width", "hole_diameter", "passage_width", "passage_height", "motor", "own"}], "stringers": [{"name", "label", "section", "width",
    "thickness", "diameter", "rigid", "angle_start", "angle_end", "symmetric", "lengths": [mm]}], "hatch": {"name", "start", "end", "depth"} or None,
    "canopy": {"name", "points", "width", "frames"} or None, "invalid": [names]}``; a former also has "reinforcement", "motor_holes", "tab" and
    their sizes."""
    try:
        from airplanedesign.modules.airPlaneFuselage import fuselageStructure as FS

        doc = _document(document)
        body = _fuselage(doc, fuselage)
        from airplanedesign.modules.airPlaneFuselage import canopy as C

        hatch, found = FS.hatchOf(body), C.canopyOf(body)
        method, folder = FS.manufacturingOf(body)
        return {"ok": True, "fuselage": body.Name, "manufacturing": {"method": method, "folder": folder}, "formers":[dict(FS.formerValues(o), name=o.Name, label=o.Label) for o in FS.formersOf(body)],
                "hatch": None if hatch is None else dict(FS.hatchValues(hatch), name=hatch.Name), "canopy": None if found is None else dict(C.values(found), name=found.Name),
                "stringers": [dict(FS.stringerValues(o), name=o.Name, label=o.Label, lengths=FS.lengthsOf(o)) for o in FS.stringersOf(body)],
                "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def add_fuselage_former(fuselage, x, values=None, document=None):
    """Add a former ``x`` mm from the nose, as ONE undo step. ``values``: ``thickness``, ``lightening`` ("none", "opening", "crossbars",
    "holes", "rectangle"), ``border``, ``bar_width``, ``hole_diameter``, ``passage_width``, ``passage_height``, ``own``."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.addFormer(body, x, **dict(values or {}))
        return body

    return _structure_change(document, change)


def set_fuselage_former(former, values, document=None):
    """Change a former as ONE undo step: ``x`` and the values of ``add_fuselage_former``. A change of lightening makes it its own (``own``),
    left alone by the settings of its segment."""
    def change(FS, doc):
        obj = _fuselage_part(doc, former, "FuselageFormer")
        body = obj.Fuselage
        FS.setFormer(obj, **dict(values))
        return body

    return _structure_change(document, change)


def delete_fuselage_former(former, document=None):
    """Delete a former, as ONE undo step."""
    def change(FS, doc):
        obj = _fuselage_part(doc, former, "FuselageFormer")
        body = obj.Fuselage
        FS.removeFormer(obj)
        return body

    return _structure_change(document, change)


def set_fuselage_segment_formers(fuselage, segment, values, document=None):
    """The formers of a segment (numbered from 0), as ONE undo step: ``count`` (so many spread between its ends), ``thickness`` and the
    lightening values of ``add_fuselage_former``, given to those that are not lightened on their own."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.setSegmentFormers(body, int(segment), **dict(values))
        return body

    return _structure_change(document, change)


def make_fuselage_segment_former(fuselage, segment, replace=False, document=None):
    """A former in the middle of a segment (numbered from 0), as ONE undo step. Refused when the segment has one between its ends already,
    unless ``replace``, which makes it again: ask the user first, its own settings are lost."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.makeSegmentFormer(body, int(segment), bool(replace))
        return body

    return _structure_change(document, change)


def duplicate_fuselage_former(former, document=None):
    """A former with the same settings, half way to the next one, as ONE undo step."""
    def change(FS, doc):
        obj = _fuselage_part(doc, former, "FuselageFormer")
        body = obj.Fuselage
        FS.duplicateFormer(obj)
        return body

    return _structure_change(document, change)


def move_fuselage_former(former, direction, document=None):
    """Move a former half way to its neighbour: ``direction`` "forward" (towards the nose) or "back". ONE undo step."""
    def change(FS, doc):
        obj = _fuselage_part(doc, former, "FuselageFormer")
        body = obj.Fuselage
        FS.moveFormer(obj, direction)
        return body

    return _structure_change(document, change)


def reinforce_fuselage_formers(fuselage, kind="doubler", values=None, document=None):
    """Reinforce the formers at the wing and the tail, as ONE undo step: ``kind`` "doubler" (a second part glued behind), "thick" (a thicker
    former, less lightened) or "none" (on all formers). ``values``: ``reinforcement_thickness`` (3), ``reinforcement_width`` (8). One former
    alone: ``set_fuselage_former`` with ``reinforcement``."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.reinforceAtSurfaces(body, kind, **dict(values or {}))
        return body

    return _structure_change(document, change)


def set_fuselage_building_tabs(fuselage, on=True, width=15.0, document=None):
    """A building tab under every former down to a common line (``on`` False: none), as ONE undo step."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.setBuildingTabs(body, on, width)
        return body

    return _structure_change(document, change)


def set_fuselage_hatch(fuselage, start, end, depth=30.0, document=None):
    """Experimental (beta). Make or change the hatch: from ``start`` to ``end`` mm from the nose, ``depth`` under the top. ONE undo step."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.setHatch(body, start, end, depth)
        return body

    return _structure_change(document, change)


def delete_fuselage_hatch(fuselage, document=None):
    """Experimental (beta). Delete the hatch, as ONE undo step."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.removeHatch(body)
        return body

    return _structure_change(document, change)


def set_fuselage_canopy(fuselage, points, width, frames=True, document=None):
    """Experimental (beta). Make or change the canopy: ``points`` ``[[x, z], ...]`` the line of its top from the front to the back (mm, in the frame of the fuselage,
    three or more), ``width`` its greatest width; ``frames``: a canopy frame on every former under it. ONE undo step."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.setCanopy(body, points, width, frames)
        return body

    return _structure_change(document, change)


def delete_fuselage_canopy(fuselage, document=None):
    """Experimental (beta). Delete the canopy, as ONE undo step."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.removeCanopy(body)
        return body

    return _structure_change(document, change)


def add_fuselage_stringer(fuselage, values=None, document=None):
    """Add a stringer, as ONE undo step. ``values``: ``section`` ("flat" or "round"), ``width`` and ``thickness`` (flat, 5), ``diameter``
    (round, 5), ``rigid`` (a straight rod; else it bends, anchored on every former), ``angle_start`` and ``angle_end`` (degrees around the
    section: 0 side, 90 top), ``symmetric`` (also on the other side, True)."""
    def change(FS, doc):
        body = _fuselage(doc, fuselage)
        FS.addStringer(body, **dict(values or {}))
        return body

    return _structure_change(document, change)


def set_fuselage_stringer(stringer, values, document=None):
    """Change a stringer (values of ``add_fuselage_stringer``), as ONE undo step."""
    def change(FS, doc):
        obj = _fuselage_part(doc, stringer, "FuselageStringer")
        body = obj.Fuselage
        FS.setStringer(obj, **dict(values))
        return body

    return _structure_change(document, change)


def delete_fuselage_stringer(stringer, document=None):
    """Delete a stringer, as ONE undo step."""
    def change(FS, doc):
        obj = _fuselage_part(doc, stringer, "FuselageStringer")
        body = obj.Fuselage
        FS.removeStringer(obj)
        return body

    return _structure_change(document, change)


def export_fuselage_parts(fuselage, folder=None, cut_width=0.0, document=None):
    """Write the DXF of the formers (``cut_width``: of the tool, added around them) and the list of the parts (``folder``: default beside the
    document). ``{"ok", "files": [paths]}``."""
    try:
        from airplanedesign.modules.airPlaneFuselage import fuselageStructure as FS

        doc = _document(document)
        return {"ok": True, "files": FS.exportStructure(_fuselage(doc, fuselage), folder, cut_width)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def model_quantities(plane, mass=None, static_margin=None, document=None):
    """The quantities of the whole model, read only. ``mass`` (g) gives the wing loading; ``static_margin`` (% of the mean chord) places the
    centre of gravity; not given: those kept on the plane (``set_model_data``), else no mass and 10 %. ``{"ok", "plane", "wing", "stabiliser", "fin" (each {"area" mm2, "span", "aspect_ratio", "root_chord",
    "tip_chord", "taper", "mac", "mac_y", "x_le", "volume" mm3} or None), "fuselage" ({"length", "volume", "wetted_area", "nose_x"} or None),
    "tail" ({"horizontal_arm", "horizontal_volume", "vertical_arm", "vertical_volume"}), "balance" ({"neutral_point_x",
    "neutral_point_percent", "cg_x", "cg_percent", "static_margin", "from_wing_leading_edge", "from_nose"}), "loading" ({"mass",
    "wing_loading" g/dm2})}``. The neutral point is an estimate from the wing and the tail alone (``core.aircraft``)."""
    try:
        from airplanedesign.modules.airPlaneAircraft import modelQuantities as MQ

        doc = _document(document)
        out = MQ.modelQuantities(_plane(doc, plane), None if mass is None else float(mass), None if static_margin is None else float(static_margin))
        return dict({"ok": True, "plane": plane}, **out)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_model_data(plane, mass=None, static_margin=None, document=None):
    """Keep on ``plane`` its mass (g, 0: unknown) and static margin (%), as ONE undo step; None: left as it is. Returns ``{"ok", "plane",
    "mass", "static_margin", "invalid"}``."""
    try:
        from airplanedesign.modules.airPlaneAircraft import modelQuantities as MQ

        doc = _document(document)
        obj = _plane(doc, plane)
        MQ.setModelData(obj, mass, static_margin)
        kept_mass, margin = MQ.modelData(obj)
        return {"ok": True, "plane": plane, "mass": kept_mass, "static_margin": margin, "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def export_model_quantities(plane, path, document=None):
    """Write the table of the quantities of ``plane`` in the CSV file ``path``. ``{"ok", "files": [path]}``."""
    try:
        from airplanedesign.modules.airPlaneAircraft import modelQuantities as MQ

        doc = _document(document)
        return {"ok": True, "files": [MQ.exportCsv(_plane(doc, plane), str(path))]}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def list_fuselage_segments(fuselage, document=None):
    """The segments of a fuselage, from the nose, read only: ``{"ok", "fuselage", "segments": [{"x", "length", "start_width", "start_height",
    "start_z", "start_shape", "start_corner_radius", "end_..."}], "invalid"}``. A segment lies between two stations."""
    try:
        from airplanedesign.core import fuselage as F
        from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO

        doc = _document(document)
        obj = _fuselage(doc, fuselage)
        return {"ok": True, "fuselage": obj.Name, "segments": F.segmentsOf(FO.stationsOf(obj)), "invalid": _invalid(doc)}
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def _edit_segments(fuselage, document, name, *arguments):
    try:
        from airplanedesign.core import fuselage as F
        from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO

        doc = _document(document)
        obj = _fuselage(doc, fuselage)
        FO.editSegments(obj, getattr(F, name), *arguments)
        return list_fuselage_segments(obj.Name, doc.Name)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def set_fuselage_segment(fuselage, segment, values, document=None):
    """Change the segment number ``segment`` (0 at the nose) as ONE undo step: ``values`` as the keys of ``list_fuselage_segments``; a new
    ``length`` moves what is behind. Refused with nothing changed. Returns as ``list_fuselage_segments``."""
    try:
        from airplanedesign.core import fuselage as F

        given = dict(values)

        def change(stations):
            for key, value in given.items():
                stations = F.setSegment(stations, int(segment), key, value)
            return stations

        from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO

        doc = _document(document)
        obj = _fuselage(doc, fuselage)
        FO.editSegments(obj, change)
        return list_fuselage_segments(obj.Name, doc.Name)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def split_fuselage_segment(fuselage, segment, document=None):
    """Cut a segment in two, as ONE undo step. Returns as ``list_fuselage_segments``."""
    return _edit_segments(fuselage, document, "splitSegment", int(segment))


def duplicate_fuselage_segment(fuselage, segment, document=None):
    """A segment of the same length after this one (what is behind moves), as ONE undo step. Returns as ``list_fuselage_segments``."""
    return _edit_segments(fuselage, document, "duplicateSegment", int(segment))


def delete_fuselage_segment(fuselage, segment, document=None):
    """Remove a segment (the next one takes its length; the last one is cut off), as ONE undo step. Returns as ``list_fuselage_segments``."""
    return _edit_segments(fuselage, document, "removeSegment", int(segment))


def _finite_number(value, name):
    """``value`` as a float, refusing non-finite numbers (NaN, infinities)."""
    import math

    number = float(value)
    if not math.isfinite(number):
        raise ValueError("%s must be finite, got %r" % (name, value))
    return number


def _finite_result(answer):
    """Refuse a computed result whose numbers overflowed to non-finite values."""
    import json

    try:
        json.dumps(answer, allow_nan=False)
    except ValueError:
        raise ValueError("computed result is not finite")
    return answer


def station_schedule(root_chord_mm, tip_chord_mm, half_span_mm, root_twist_deg,
                     tip_twist_deg, sweep_deg, n_stations=2):
    """Straight-taper station schedule as plain JSON data (``API_VERSION`` 2: signatures and
    result keys changed from the unreleased 1.x helpers):
    ``{"ok", "stations": [{"station_mm", "x_ref_mm", "twist_deg", "sign", "chord_mm"}]}``,
    root (``s = 0``) to tip (``s = half_span_mm``), starboard half (``sign`` 1.0). Workbench
    frame: span along Y (``station_mm`` is the spanwise distance from the root), chord and
    quarter-chord sweep along X (``x_ref_mm = tan(sweep_deg) * s``). Angles are in degrees and
    the twist interpolates linearly from ``root_twist_deg`` to ``tip_twist_deg`` (the panel
    ``TipTwist`` convention). ``n_stations >= 2`` samples the law inclusively at both ends; the
    default returns the two end stations. Chords and half-span must be positive and every
    number finite. Pure math: no document, no FreeCAD objects, every value a plain number."""
    try:
        import math

        root_chord_mm = _finite_number(root_chord_mm, "root_chord_mm")
        tip_chord_mm = _finite_number(tip_chord_mm, "tip_chord_mm")
        half_span_mm = _finite_number(half_span_mm, "half_span_mm")
        root_twist_deg = _finite_number(root_twist_deg, "root_twist_deg")
        tip_twist_deg = _finite_number(tip_twist_deg, "tip_twist_deg")
        sweep_deg = _finite_number(sweep_deg, "sweep_deg")
        n_stations = _finite_number(n_stations, "n_stations")
        if n_stations != int(n_stations) or n_stations < 2:
            raise ValueError("n_stations must be an integer >= 2, got %r"
                             % (n_stations,))
        n_stations = int(n_stations)
        if half_span_mm <= 0:
            raise ValueError("half_span_mm must be > 0, got %r" % (half_span_mm,))
        if root_chord_mm <= 0 or tip_chord_mm <= 0:
            raise ValueError("chords must be > 0, got root %r tip %r"
                             % (root_chord_mm, tip_chord_mm))
        stations = []
        for i in range(n_stations):
            s = half_span_mm * i / (n_stations - 1)
            stations.append({
                "station_mm": s,
                "x_ref_mm": math.tan(math.radians(sweep_deg)) * s,
                "twist_deg": root_twist_deg + (tip_twist_deg - root_twist_deg)
                * (s / half_span_mm),
                "sign": 1.0,
                "chord_mm": root_chord_mm + (tip_chord_mm - root_chord_mm)
                * (s / half_span_mm),
            })
        return _finite_result({"ok": True, "stations": stations})
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def section_coords_mm(coords, chord_mm):
    """Unit-chord section -> section-plane ``[u, v]`` mm pairs as plain JSON data
    (``API_VERSION`` 2): ``{"ok", "points": [[u, v], ...]}`` with the quarter-chord point
    as origin (``u = (x - 0.25) * chord``, ``v = z * chord``). ``coords`` is a list of ``[x, z]``
    unit-chord pairs, trailing edge first, upper surface to the nose, lower surface back. A
    duplicated closing point at a sharp trailing edge is dropped (1e-12 threshold). The chord
    must be positive and every number finite. Pure math: no FreeCAD objects."""
    try:
        chord_mm = _finite_number(chord_mm, "chord_mm")
        if chord_mm <= 0:
            raise ValueError("chord_mm must be > 0, got %r" % (chord_mm,))
        points = [[(_finite_number(x, "x") - 0.25) * chord_mm,
                   _finite_number(z, "z") * chord_mm] for x, z in coords]
        if len(points) > 1 and abs(points[0][0] - points[-1][0]) < 1e-12 \
                and abs(points[0][1] - points[-1][1]) < 1e-12:
            points.pop()
        return _finite_result({"ok": True, "points": points})
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def _frame_point(station_mm, x_ref_mm, twist_deg, sign, u, v):
    """Section-plane ``(u, v)`` mm -> global ``[x, y, z]`` mm for one station frame."""
    import math

    ca, sa = math.cos(math.radians(twist_deg)), math.sin(math.radians(twist_deg))
    return [x_ref_mm + u * ca + v * sa, sign * station_mm, -u * sa + v * ca]


def station_point(station_mm, x_ref_mm, twist_deg, sign, u, v):
    """One section-plane ``(u, v)`` mm point -> global ``[x, y, z]`` mm as plain JSON data
    (``API_VERSION`` 2): ``{"ok", "point": [x, y, z]}``. Workbench frame:
    span along Y (``sign * station_mm``), chord along +X (aft) and thickness along +Z, rotated
    by ``twist_deg`` (degrees) about the quarter-chord point ``(x_ref_mm, sign * station_mm, 0)``.
    Every number must be finite. Pure math: no ``FreeCAD.Placement`` or ``Wire`` is returned."""
    try:
        return _finite_result({"ok": True, "point": _frame_point(
            _finite_number(station_mm, "station_mm"),
            _finite_number(x_ref_mm, "x_ref_mm"),
            _finite_number(twist_deg, "twist_deg"),
            _finite_number(sign, "sign"),
            _finite_number(u, "u"), _finite_number(v, "v"))})
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)


def station_points(station_mm, x_ref_mm, twist_deg, sign, points):
    """Map a list of section-plane ``[u, v]`` mm pairs through one station frame, as plain JSON
    data (``API_VERSION`` 2): ``{"ok", "points": [[x, y, z], ...]}``. Same
    frame law as :func:`station_point`, applied to every pair in order. Every number must be
    finite."""
    try:
        station_mm = _finite_number(station_mm, "station_mm")
        x_ref_mm = _finite_number(x_ref_mm, "x_ref_mm")
        twist_deg = _finite_number(twist_deg, "twist_deg")
        sign = _finite_number(sign, "sign")
        return _finite_result({"ok": True, "points": [_frame_point(
            station_mm, x_ref_mm, twist_deg, sign,
            _finite_number(u, "u"), _finite_number(v, "v")) for u, v in points]})
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)
