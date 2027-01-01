"""What the rib editor does to ribs, without any user interface: read the profile
settings of a rib, find the ribs of its panel / wing, apply settings to them."""


from freecad.AirPlaneDesign.core import profile as core
from freecad.AirPlaneDesign.undo import undoStep

SCOPES = ("rib", "panel", "wing")


def wingRoot(wing):
    """The root rib of ``wing``. A wing converted from an older release has an empty ``RootRib``:
    its lowest rib is used. ``None`` for a wing whose panels hold no rib list (older release)."""
    root = getattr(wing, "RootRib", None)
    if root is not None:
        return root
    ribs = [r for p in wing.WingPanels for r in (getattr(p, "Ribs", None) or [])]
    return min(ribs, key=lambda r: r.Placement.Base.y) if ribs else None


def requireRoot(wing):
    """``wingRoot(wing)``, or a ``ValueError`` that says what to do when the wing has none."""
    root = wingRoot(wing)
    if root is None:
        raise ValueError("%s has no root rib: add a panel to it, or convert it if it was made with an older release" % wing.Label)
    return root


def specOfRib(rib):
    """The profile settings of ``rib`` as a ``core.profile`` spec (+ ``chord``)."""
    naca = rib.NacaProfil != ""
    return {
        "source": "naca" if naca else "dat",
        "naca": rib.NacaProfil if naca else "2412",
        "points": int(rib.NacaNbrPoint) if naca and int(rib.NacaNbrPoint) >= 5 else 50,
        "finite_te": bool(rib.finite_TE),
        "dat": "" if naca else rib.RibProfil,
        "use_spline": bool(rib.useSpline),
        "split_spline": bool(rib.splitSpline),
        "thickness": float(rib.Thickness),
        "thickness_side": getattr(rib, "ThicknessSide", "+Y"),
        "chord": float(rib.Chord),
    }


def panelsOf(rib):
    """The wing panels whose ``Ribs`` list holds ``rib`` (two for a junction rib)."""
    # the structure bodies (spar, comb) also list their ribs: only a panel has hull curves
    return [o for o in rib.InList if "Hullcurves" in o.PropertiesList and "Ribs" in o.PropertiesList and rib in o.Ribs]


def wingOf(panel):
    return next((o for o in panel.InList if "WingPanels" in o.PropertiesList and panel in o.WingPanels), None)


def generated(rib):
    """True if a wing panel owns the chord and position of ``rib`` (its chord is
    rewritten at every recompute: only the profile can be edited)."""
    return bool(panelsOf(rib))


def targets(rib, scope):
    """The ribs a change applied with ``scope`` reaches: this rib, every rib of
    the panel(s) it belongs to, or every rib of the wing (root rib included)."""
    if scope not in SCOPES:
        raise ValueError("scope must be one of %s" % ", ".join(SCOPES))
    if scope == "rib":
        return [rib]
    panels = panelsOf(rib)
    if not panels:
        # the root rib of a wing whose first panel has its own tilted root rib is in no panel's list
        wing = next((o for o in rib.InList if "WingPanels" in o.PropertiesList and getattr(o, "RootRib", None) is rib), None)
        if wing is None or scope != "wing":
            return [rib]
        panels = list(wing.WingPanels)
    found = []

    def add(r):
        if r is not None and r not in found:
            found.append(r)

    if scope == "panel":
        for panel in panels:
            add(getattr(panel, "Base", None))
            for r in panel.Ribs:
                add(r)
    else:
        wing = next((w for w in map(wingOf, panels) if w is not None), None)
        if wing is None:
            return targets(rib, "panel")
        add(getattr(wing, "RootRib", None))
        for panel in wing.WingPanels:
            add(getattr(panel, "Base", None))
            for r in panel.Ribs:
                add(r)
    return found


def _set(obj, name, value):
    """Write a property only when it changes (an unchanged write would touch the rib)."""
    current = getattr(obj, name)
    if hasattr(current, "Value"):
        current = current.Value
    if current != value:
        setattr(obj, name, value)


def owningPanel(rib):
    """The panel whose ``RibThickness`` the thickness of ``rib`` follows: the first one, from the root, that lists it (a
    junction rib belongs to the panel before it), or None for a rib that is in no panel."""
    panels = panelsOf(rib)
    owners = [p for p in panels if "RibThickness" in p.PropertiesList and rib in p.Proxy.ownedRibs(p)]
    return owners[0] if owners else None


def apply(rib, spec, scope="rib", chord=True):
    """Apply the profile settings of ``spec`` to the ribs ``scope`` designates and
    recompute; one undo step. The chord is applied only to this rib, only when no
    panel owns it (``chord=False`` to leave it alone). Returns the ribs changed.

    **The thickness is set per panel, never for the whole wing**: ``scope`` ``rib`` gives it to that rib alone (until the ribs
    of its panel are rebuilt), ``panel`` makes it the ``RibThickness`` of the panel that owns the rib (its ribs get it, and keep it
    when they are rebuilt), ``wing`` leaves the thickness and its side alone.
    Raises ``ValueError`` (nothing is touched) if ``spec`` is wrong."""
    problem = core.validate(spec)
    if problem:
        raise ValueError(problem)
    doc = rib.Document
    ribs = targets(rib, scope)
    with undoStep(doc, "Rib profile"):  # re-entrant: joined when the caller already opened a step; it recomputes before the commit
        for r in ribs:
            if spec["source"] == "naca":
                _set(r, "RibProfil", str(spec["naca"]).strip())
                _set(r, "NacaProfil", str(spec["naca"]).strip())
                _set(r, "NacaNbrPoint", int(spec["points"]))
                _set(r, "finite_TE", bool(spec["finite_te"]))
            else:
                _set(r, "NacaProfil", "")
                _set(r, "RibProfil", spec["dat"])
            _set(r, "useSpline", bool(spec["use_spline"]))
            _set(r, "splitSpline", bool(spec["split_spline"]))
            if scope == "rib":
                _set(r, "Thickness", float(spec["thickness"]))
            if scope != "wing":
                _set(r, "ThicknessSide", spec["thickness_side"])
        if scope == "panel":
            owner = owningPanel(rib)
            if owner is not None:
                _set(owner, "RibThickness", float(spec["thickness"]))
                owner.Proxy._applyRibThickness(owner)  # also when the panel already had that value and an individual rib did not
        if chord and scope == "rib" and not generated(rib) and spec.get("chord"):
            _set(rib, "Chord", float(spec["chord"]))
    return ribs
