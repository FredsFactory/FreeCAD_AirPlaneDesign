"""The state of a document as plain data, to prove that an Undo gives everything back (roadmap 8.1.4; the method of ``spike_undo_grouping.py``).

``fingerprint(doc)``: the names of all objects, per rib its chord / placement / thickness, per panel its rib list and parameters, every sketch
point, the bounding box and the area of the shapes of the wings and panels, and the plane's lists. ``diff(a, b)`` names what differs.

A shape read back by Undo / Redo in the interface comes from its stored BREP: its bounding box moves by up to ~0.2 mm (the box of a surface
is taken from its poles; 0.03 mm on a plain wing, 0.18 mm seen with modified profiles) and its AREA does not, so the area is the strict signal (1e-5
relative) and the box a loose one (0.5 mm)."""


def r3(v):
    return round(float(v), 3)


def fingerprint(doc):
    fp = {"objects": sorted(o.Name for o in doc.Objects), "invalid": sorted(o.Name for o in doc.Objects if "Invalid" in o.State), "ribs": {}, "panels": {}, "sketches": {}, "shapes": {}, "links": {}}
    for o in doc.Objects:
        props = o.PropertiesList
        if "Chord" in props and "Placement" in props and "Thickness" in props:
            fp["ribs"][o.Name] = [r3(o.Chord), [r3(v) for v in o.Placement.Base], r3(o.Placement.Rotation.Angle), r3(o.Thickness)]
        elif "Hullcurves" in props and "Ribs" in props:
            prev = getattr(o, "PreviousPanel", None)
            fp["panels"][o.Name] = [[r.Name for r in o.Ribs], int(o.IntermediateRibs), r3(o.TipTwist), r3(o.RibThickness) if "RibThickness" in props else 0.0,
                                    int(getattr(o, "Segment", -1)), prev.Name if prev else None]
        if "WingPanels" in props:
            fp["links"][o.Name] = [[p.Name for p in o.WingPanels]]
        if "Wings" in props:
            fp["links"][o.Name] = [[w.Name for w in (o.Wings or [])], [g.Name for g in (o.Group or [])]]
        if o.TypeId == "Sketcher::SketchObject":
            fp["sketches"][o.Name] = [[r3(v) for v in (g.StartPoint.x, g.StartPoint.y, g.EndPoint.x, g.EndPoint.y)] for g in o.Geometry if hasattr(g, "StartPoint")]
        if o.isDerivedFrom("Part::Feature") and getattr(o, "Shape", None) is not None and not o.Shape.isNull() and ("Hullcurves" in props or "WingPanels" in props):
            b = o.Shape.BoundBox
            fp["shapes"][o.Name] = [float(v) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax, o.Shape.Area)]
    return fp


def diff(a, b):
    """What differs between two fingerprints, readable (at most 8 entries)."""
    out = []
    for part in a:
        if part == "shapes":
            keys = sorted(set(a[part]) | set(b[part]))
            for k in keys:
                if k not in a[part] or k not in b[part]:
                    out.append("shapes.%s (only in one)" % k)
                    continue
                box = max(abs(u - v) for u, v in zip(a[part][k][:6], b[part][k][:6]))
                area = abs(a[part][k][6] - b[part][k][6]) / max(a[part][k][6], 1.0)
                if box > 0.5 or area > 1e-5:
                    out.append("shapes.%s (box %.3f mm, area %.1e)" % (k, box, area))
        elif a[part] != b[part]:
            if isinstance(a[part], dict):
                keys = sorted(set(a[part]) | set(b[part]))
                out += ["%s.%s" % (part, k) for k in keys if a[part].get(k) != b[part].get(k)]
            else:
                out.append("%s: %s vs %s" % (part, [x for x in a[part] if x not in b[part]][:4], [x for x in b[part] if x not in a[part]][:4]))
    return out[:8]
