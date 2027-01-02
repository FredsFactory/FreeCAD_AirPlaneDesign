"""The selection rule of the editing commands (roadmap 8.1.1): what an icon does with the current selection.

One rule for every command that opens an editor, so that a person learns it once and a test can state it:

* **wing**: the first selected object that belongs to a wing decides. A wing is itself; a wing panel, a rib (of a
  panel or the root rib) and a structure element (spar, key, comb, or their bodies) give the wing that holds them;
* **nothing selected**: the wing of the document **if there is exactly one**, otherwise the command is not active;
* **rib**: the first selected rib (a rib is edited on its own, never through its wing).

Pure Python on duck-typed objects (``PropertiesList``, ``InList``, ``Proxy``): no FreeCAD import, so it is tested with
plain fakes and without an interface. ``reason`` is a stable key, translated by the command that shows it."""

STRUCTURE_PROXIES = ("WingSpar", "WingSparBody", "WingKey", "WingKeyBody", "WingComb", "WingCombBody")

NO_SELECTION = "no-selection"  # nothing selected and the document holds no wing, or several
NOT_A_WING_PART = "not-a-wing-part"  # something is selected but it belongs to no wing
NOT_A_RIB = "not-a-rib"


def _props(obj):
    return getattr(obj, "PropertiesList", None) or []


def _proxy(obj):
    return type(getattr(obj, "Proxy", None)).__name__


def isWing(obj):
    return "WingPanels" in _props(obj)


def isPanel(obj):
    # the structure bodies (spar, comb) also list their ribs: only a panel has hull curves
    return "Hullcurves" in _props(obj) and "Ribs" in _props(obj)


def isRib(obj):
    return _proxy(obj) == "WingRib"


def wingOfPanel(panel):
    return next((w for w in getattr(panel, "InList", []) if isWing(w) and panel in (w.WingPanels or [])), None)


def wingOf(obj):
    """The wing that ``obj`` belongs to (a wing, a panel, a rib, a structure element), or None."""
    if obj is None:
        return None
    if isWing(obj):
        return obj
    if isPanel(obj):
        return wingOfPanel(obj)
    if isRib(obj):
        for holder in getattr(obj, "InList", []):
            if isPanel(holder) and obj in (holder.Ribs or []):
                wing = wingOfPanel(holder)
                if wing is not None:
                    return wing
        # the root rib is held by the wing itself
        return next((w for w in getattr(obj, "InList", []) if isWing(w)), None)
    if _proxy(obj) in STRUCTURE_PROXIES or any(isWing(o) for o in getattr(obj, "InList", [])):
        return next((w for w in getattr(obj, "InList", []) if isWing(w)), None)
    return None


def wingFor(selection, documentObjects=()):
    """``(wing, None)``, or ``(None, reason)`` with the reason one of the module constants."""
    for obj in selection:
        wing = wingOf(obj)
        if wing is not None:
            return wing, None
    if selection:
        return None, NOT_A_WING_PART
    wings = [o for o in documentObjects if isWing(o)]
    if len(wings) == 1:
        return wings[0], None
    return None, NO_SELECTION


def ribFor(selection):
    """``(rib, None)``, or ``(None, NOT_A_RIB)`` when no selected object is a rib."""
    rib = next((o for o in selection if isRib(o)), None)
    return (rib, None) if rib is not None else (None, NOT_A_RIB)
