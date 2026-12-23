"""Automation facade (roadmap 7.10): stable, versioned functions for scripts, scenarios and AI clients.

* **No Qt, no GUI**: everything here also runs in ``freecadcmd``.
* **Names in, JSON out**: documents and objects are designated by name (strings); every function returns
  a plain ``dict`` that ``json.dumps`` accepts, with ``"ok"`` true or false. A wrong request returns
  ``{"ok": False, "error": "..."}``, it does not raise; nothing is half applied.
* **Stable**: scenarios and skills call only this module, never the internal ones, so that a refactoring
  or the reshaped interface of 0.8.1 does not break them. ``tests/test_automation_contract.py`` pins the
  names, the parameters and the keys of the results; change ``API_VERSION`` when one of them changes.

``model_quantities(plane)`` will join them with the fuselage (0.8.7)."""

API_VERSION = 1

__all__ = ["API_VERSION", "create_wing", "list_panels", "set_rib_thickness", "apply_planform", "check_wing", "wing_quantities", "set_root_incidence", "set_wing_role", "wrap_wing_in_frame", "set_frame_placement", "set_wing_symmetry", "describe_plane", "set_panel_rib_thickness"]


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
                     "global_position": [round(v, 4) for v in r.getGlobalPlacement().Base]} for r in p.Ribs]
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
    not projected: +0.45 % of area for 10 degrees of twist at the tip). Nothing is written in the document."""
    try:
        from airplanedesign.modules.airPlaneWing import wingQuantities as WQ

        doc = _document(document)
        w = _wing(doc, wing)
        return {"ok": True, "wing": w.Name, "quantities": WQ.wingQuantities(w, symmetric=None if symmetric is None else bool(symmetric))}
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
                "three_views_file": str(obj.getPropertyByName("_3viewsFile") or ""), "group": [o.Name for o in obj.Group]}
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
