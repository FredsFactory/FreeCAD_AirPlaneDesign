"""What the wing dock shows (roadmap 8.1.3): a summary of each panel of a wing, and which panel a selection designates.

No Qt here: the dock (``wingDock.py``) only draws what this module computes, and a test can check it without an interface.
Read-only on the document; the per-panel editing of 8.1.4 will write through the same objects the editors use."""

import os
import re

from freecad.AirPlaneDesign import selection as SEL


def isAlive(obj):
    """False for an object that was deleted (touching it raises ``ReferenceError``)."""
    try:
        obj.Name  # noqa: B018 - raises on a deleted object
        return obj.Document is not None
    except (ReferenceError, AttributeError):
        return False


def isReadable(wing):
    """True when the dock can show ``wing``: it has panels and every panel holds its list of ribs (an older wing does not,
    its panels hold one sketch each: the dock then says so and offers the conversion)."""
    panels = list(getattr(wing, "WingPanels", None) or [])
    return bool(panels) and all("Ribs" in p.PropertiesList and p.Ribs for p in panels)


def profileName(value):
    """A readable profile name: the NACA code as ``NACA 2412``, a ``.dat`` file by its name without folder and extension."""
    text = str(value or "").strip()
    stem = os.path.splitext(os.path.basename(text))[0] if (os.sep in text or "/" in text or text.lower().endswith(".dat")) else text
    match = re.fullmatch(r"(?i)(?:naca[\s_-]*)?(\d{4,5})", stem)  # a code stored with or without the word NACA
    return "NACA %s" % match.group(1) if match else stem


def profileOf(rib):
    return profileName((rib.NacaProfil or str(rib.RibProfil)) if "NacaProfil" in rib.PropertiesList else str(rib.RibProfil))


def summary(panel, index):
    """One row of the dock: ``{"name", "label", "index" (from 1), "root_chord", "tip_chord", "span" (local Y, mm), "ribs"
    (intermediate), "thickness" (per panel, mm), "profile" (root rib)}``."""
    ribs = list(panel.Ribs)
    root, tip = ribs[0], ribs[-1]
    return {
        "name": panel.Name,
        "label": panel.Label,
        "index": index,
        "root_chord": float(root.Chord),
        "tip_chord": float(tip.Chord),
        "span": abs(float(tip.Placement.Base.y) - float(root.Placement.Base.y)),
        "ribs": int(panel.IntermediateRibs) if "IntermediateRibs" in panel.PropertiesList else max(len(ribs) - 2, 0),
        "thickness": float(panel.RibThickness) if "RibThickness" in panel.PropertiesList else 0.0,
        "profile": profileOf(root),
    }


def summaries(wing):
    """``[summary, ...]`` root to tip; empty for a wing the dock cannot read (see ``isReadable``)."""
    if not isReadable(wing):
        return []
    return [summary(p, i) for i, p in enumerate(wing.WingPanels, 1)]


def title(row):
    """The line of a panel in the list: its number, its span and its chords."""
    return "%d · %s\n%.0f mm · %.0f → %.0f" % (row["index"], row["label"], row["span"], row["root_chord"], row["tip_chord"])


def panelOf(objects, wing):
    """The panel of ``wing`` that the selection designates: a selected panel, else the first panel that holds a selected rib,
    else None."""
    panels = list(wing.WingPanels or [])
    for obj in objects:
        if obj in panels:
            return obj
    for obj in objects:
        if SEL.isRib(obj):
            holder = next((p for p in panels if "Ribs" in p.PropertiesList and obj in p.Ribs), None)
            if holder is not None:
                return holder
    return None
