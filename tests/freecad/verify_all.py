"""Run INSIDE FreeCAD (MCP execute_python_file or the Python console).

Checks that saved documents still load and recompute identically:
  * the 6 examples: every proxy restored, 0 invalid object;
  * tests/data/pre-rename.FCStd against pre-rename.expected.json;
  * rib rebuild of the 12 Hawker Tempest panels against docs/baseline/ribs_baseline.json;
  * a save -> reload round trip of the pre-rename document, and the module
    paths written by that save.
Prints one line per check and a final PASS/FAIL.
"""
import contextlib, glob, io, json, os, re, sys, tempfile, zipfile
import FreeCAD

# The checks compare texts: show the English source texts even when FreeCAD runs in French (check 30 turns this off)
os.environ["AIRPLANEDESIGN_SOURCE_LANG"] = "1"

def _workbench_root():
    """Root of the workbench, whoever runs the script and wherever it is installed:
    ``AIRPLANEDESIGN_ROOT``, else three levels above this file (when FreeCAD gives it
    a ``__file__``), else the user's ``Mod/AirPlaneDesign`` folder."""
    root = os.environ.get("AIRPLANEDESIGN_ROOT")
    if root:
        return root
    try:
        return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    except NameError:  # executed with exec() and no __file__
        return os.path.join(FreeCAD.getUserAppDataDir(), "Mod", "AirPlaneDesign")


BASE = _workbench_root()
PURGE = ("App", "airplanedesign", "airPlanePlane", "airPlaneRib", "airPlaneWing", "airPlaneWPanel", "airPlanePanel")
results = []


def check(name, ok, detail: object = ""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + (" — " + str(detail) if detail else ""))


def shape_rec(o):
    s = o.Shape; b = s.BoundBox
    return [s.ShapeType, round(s.Volume, 3), round(s.Area, 3)] + [round(v, 3) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]


def fresh_modules():
    for m in [m for m in sys.modules if m.split(".")[0] in PURGE]:
        del sys.modules[m]


def quiet():
    return contextlib.redirect_stdout(io.StringIO())


fresh_modules()
with quiet():
    # 1. examples
    ex = []
    for f in sorted(glob.glob(BASE + "/examples/*.FCStd")):
        d = FreeCAD.openDocument(f); d.recompute()
        ex.append((os.path.basename(f),
                   [o.Name for o in d.Objects if "Invalid" in o.State],
                   [o.Name for o in d.Objects if o.TypeId.endswith("FeaturePython") and getattr(o, "Proxy", None) is None]
                   + [o.Name + "(view)" for o in d.Objects if o.TypeId.endswith("FeaturePython") and getattr(o, "ViewObject", None) is not None and getattr(o.ViewObject, "Proxy", None) in (None, "")]))
        FreeCAD.closeDocument(d.Name)
for n, inv, nop in ex:
    check("example " + n, not inv and not nop, {"invalid": inv, "no_proxy": nop} if inv or nop else "")

# 1b. tree view hierarchy: a rib referenced by a wing panel must be claimed by it
tree_problems = []
with quiet():
    for f in sorted(glob.glob(BASE + "/examples/*.FCStd")) + [BASE + "/tests/data/pre-rename.FCStd"]:
        d = FreeCAD.openDocument(f)
        for rib in d.Objects:
            if type(getattr(rib, "Proxy", None)).__name__ != "WingRib":
                continue
            for parent in rib.InList:
                if type(getattr(parent, "Proxy", None)).__name__ not in ("WingPanel", "WingSPanel"):
                    continue
                vp = getattr(getattr(parent, "ViewObject", None), "Proxy", None)
                try:
                    claimed = [c.Name for c in (vp.claimChildren() or [])]
                except Exception as e:
                    claimed = []
                if rib.Name not in claimed:
                    tree_problems.append((os.path.basename(f), parent.Name, rib.Name))
        FreeCAD.closeDocument(d.Name)
check("tree view: ribs are claimed by their wing panel", not tree_problems, tree_problems[:4])

# 2. pre-rename document
exp = json.load(open(BASE + "/tests/data/pre-rename.expected.json"))
with quiet():
    d = FreeCAD.openDocument(BASE + "/tests/data/pre-rename.FCStd"); d.recompute()
    got = {o.Name: shape_rec(o) for o in d.Objects if hasattr(o, "Shape") and not o.Shape.isNull() and o.TypeId.endswith("FeaturePython")}
    inv = [o.Name for o in d.Objects if "Invalid" in o.State]
    nop = [o.Name for o in d.Objects if o.TypeId.endswith("FeaturePython") and getattr(o, "Proxy", None) is None]
    nop += [o.Name + "(view)" for o in d.Objects if o.TypeId.endswith("FeaturePython") and getattr(o, "ViewObject", None) is not None and getattr(o.ViewObject, "Proxy", None) in (None, "")]
    out = os.path.join(tempfile.mkdtemp(), "roundtrip.FCStd"); d.saveAs(out); FreeCAD.closeDocument(d.Name)
    d2 = FreeCAD.openDocument(out); d2.recompute()
    got2 = {o.Name: shape_rec(o) for o in d2.Objects if hasattr(o, "Shape") and not o.Shape.isNull() and o.TypeId.endswith("FeaturePython")}
    inv2 = [o.Name for o in d2.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d2.Name)
check("pre-rename: values == expected", got == exp["shapes"] and not inv and not nop, {"invalid": inv, "no_proxy": nop})
check("pre-rename: save/reload identical", got2 == got and not inv2)
xml = zipfile.ZipFile(out).read("Document.xml").decode()
mods = sorted(set(re.findall(r'module="([^"]*)"', xml)))
print("INFO module paths written by save:", mods)
check("saved module paths are not the legacy 'App.' ones" if "airplanedesign" in sys.modules or any(m.startswith("airplanedesign") for m in mods) else "saved module paths (info)",
      True if not any(m.startswith("airplanedesign") for m in mods) else not any(m.startswith("App.") for m in mods))

# 3. rib baseline
ref = json.load(open(BASE + "/docs/baseline/ribs_baseline.json"))
snap = {}
with quiet():
    for f in sorted(glob.glob(BASE + "/examples/HawkerTempest*.FCStd")):
        d = FreeCAD.openDocument(f); d.recompute()
        for n in [o.Name for o in d.Objects if hasattr(o, "Ribs") and hasattr(o, "Hullcurves")]:
            p = d.getObject(n)
            p.Proxy.deleteAllRib(p); p.Proxy.execute(p, False); d.recompute()
            snap[os.path.basename(f) + ":" + n] = {
                "n": len(p.Ribs), "vol": round(p.Shape.Volume, 3),
                "ribs": [[round(float(r.Chord), 4)] + [round(v, 4) for v in r.Placement.Base] + [round(v, 4) for v in r.Placement.Rotation.Axis] + [round(r.Placement.Rotation.Angle, 5)] for r in p.Ribs],
                "invalid": "Invalid" in p.State}
        FreeCAD.closeDocument(d.Name)
# rib placement invariants (independent of the baseline): ribs are distinct and
# the first/last ones sit on the ends of the path
geo_problems = []
with quiet():
    for f in sorted(glob.glob(BASE + "/examples/HawkerTempest2-complete.FCStd")):
        d = FreeCAD.openDocument(f); d.recompute()
        for n in [o.Name for o in d.Objects if hasattr(o, "Ribs") and hasattr(o, "Hullcurves")]:
            p = d.getObject(n)
            p.Proxy.deleteAllRib(p); p.Proxy.execute(p, False); d.recompute()  # test the code, not the stored ribs
            bases = [tuple(round(c, 3) for c in r.Placement.Base) for r in p.Ribs]
            if len(set(bases)) != len(bases):
                geo_problems.append((p.Name, "duplicate ribs"))
            pts = [v.Point for v in p.Path.Shape.Vertexes]
            pb = p.Path.Shape.BoundBox
            ax = max({"x": pb.XLength, "y": pb.YLength, "z": pb.ZLength}.items(), key=lambda kv: kv[1])[0]
            lo, hi = min(getattr(v, ax) for v in pts), max(getattr(v, ax) for v in pts)
            vals = [getattr(r.Placement.Base, ax) for r in p.Ribs]
            if abs(min(vals) - lo) > 1.0 or abs(max(vals) - hi) > 1.0:
                geo_problems.append((p.Name, "ribs span %.1f..%.1f, path %.1f..%.1f" % (min(vals), max(vals), lo, hi)))
        FreeCAD.closeDocument(d.Name)
check("ribs: distinct and spanning the whole path", not geo_problems, geo_problems[:3])
same = sum(snap.get(k) == v for k, v in ref.items())
check("ribs rebuild == baseline (%d/%d panels)" % (same, len(ref)), same == len(ref))
# 4. creation commands with a Wing selected (what the toolbar buttons do)
def _wing_doc(skeleton=False):
    import airplanedesign.modules.airPlaneWing.airPlaneWing as W
    d = FreeCAD.newDocument("cmdcheck")
    w = d.addObject("Part::FeaturePython", "Wing"); W.Wing(w, []); W.ViewProviderWing(w.ViewObject)
    if skeleton:   # root rib + the three single sketches, no panel yet (what the Wing command leaves before its first panel)
        import airplanedesign.modules.airPlaneWing.wingCommand as _WCmd
        _WCmd.createWingSkeleton(d, w)
    import FreeCADGui
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(w)
    return d, w

with quiet():
    import airplanedesign.modules.airPlaneWing.airPlaneWPanel as _P
    import airplanedesign.modules.airPlaneWing.airPlaneWingWizard as _Z
    import airplanedesign.modules.airPlaneWing.wizardDialog as _D
    _D.WizardDialog.exec_ = lambda self: 1      # accept the example the dialog opens with (3 panels)
    cmd_res = {}
    for label, run, skeleton in (("panel button, one wing", lambda: _P.CommandWPanel().Activated(), True),
                                 ("wing wizard, one wing", lambda: _Z.CommandWingWizard().Activated(), False)):
        d, w = _wing_doc(skeleton)
        import FreeCADGui as _G
        if not skeleton:
            _G.Selection.clearSelection()            # the wizard builds a new wing: nothing selected
        run(); d.recompute()
        target = w if skeleton else next((o for o in d.Objects if hasattr(o, "WingPanels") and o is not w and o.WingPanels), None)
        cmd_res[label] = (len(target.WingPanels) if target is not None else 0, [o.Name for o in d.Objects if "Invalid" in o.State],
                          [o.Name for o in d.Objects if o.Name.startswith("Rib") and "Touched" in o.State])
        FreeCAD.closeDocument(d.Name)
for label, (n, inv, touched) in cmd_res.items():
    check("command: " + label, n >= 1 and not inv and not touched, {"panels": n, "invalid": inv, "ribs touched": touched})

# 5. wing creation: skeleton + first panel (root rib, tip rib, edges), no side effect on the workbench
with quiet():
    import FreeCADGui
    import airplanedesign.modules.airPlaneWing.airPlaneWing as _W
    wb_before = FreeCADGui.activeWorkbench().name()
    d = FreeCAD.newDocument("skeleton")
    _W.CommandWing().Activated()          # no recompute afterwards: what the button does
    wing = d.getObject("Wing")
    names_all = [o.Name for o in d.Objects]
    skel_ok = (wing.RootRib.Name == "WingRootRib" and [e.Name for e in wing.WingEdges] == ["WingPath", "WingLeadingEdge", "WingTrailingEdge"]
               and (wing.PathSketch.Name, wing.LeadingEdgeSketch.Name, wing.TrailingEdgeSketch.Name) == ("WingPath", "WingLeadingEdge", "WingTrailingEdge"))
    panels = [p.Name for p in wing.WingPanels]
    panel = wing.WingPanels[0] if panels else None
    chords = [round(float(r.Chord), 1) for r in panel.Ribs] if panel else []
    labels = sorted(o.Label for o in d.Objects if o.TypeId == "Sketcher::SketchObject")
    reads = panel is not None and int(panel.Segment) == 0 and panel.LeadingEdge is wing.LeadingEdgeSketch and panel.TrailingEdge is wing.TrailingEdgeSketch and panel.Path is wing.PathSketch
    tip_label = panel.Ribs[-1].Label if panel else None
    right_after = {
        "tip rib shape": bool(panel) and not panel.Ribs[-1].Shape.isNull(),
        "panel faces": len(panel.Shape.Faces) if panel else 0,
        "touched": [o.Name for o in d.Objects if o.Name in ("WingRootRib", "Rib", "WingPanel0") and "Touched" in o.State],
    }
    path_ends = [tuple(round(c, 3) for c in v.Point) for v in wing.PathSketch.Shape.Vertexes]
    le_ends = [tuple(round(c, 3) for c in v.Point) for v in wing.LeadingEdgeSketch.Shape.Vertexes]
    path_on_le = bool(path_ends) and sorted(path_ends) == sorted(le_ends)   # same two points: the line is the leading edge
    inv = [o.Name for o in d.Objects if "Invalid" in o.State]
    wb_after = FreeCADGui.activeWorkbench().name()
    sel = [x.ObjectName for x in FreeCADGui.Selection.getSelectionEx()]
    # a second panel from the same skeleton through the panel button (one Wing selected)
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wing)
    _P.CommandWPanel().Activated(); d.recompute()
    panels2 = [p.Name for p in wing.WingPanels]
    ribs2 = [o.Name for o in d.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib"]
    chained = len(wing.WingPanels) == 2 and wing.WingPanels[1].Base is wing.WingPanels[0].Ribs[-1] and wing.WingPanels[1].Ribs[0] is wing.WingPanels[0].Ribs[-1]
    inv2 = [o.Name for o in d.Objects if "Invalid" in o.State]
    dup = [e.Name for e in wing.WingEdges] != ["WingPath", "WingLeadingEdge", "WingTrailingEdge"]
    FreeCAD.closeDocument(d.Name)
check("new wing: root rib and the three single sketches (path, leading edge, trailing edge) linked", skel_ok, names_all)
rib_objs = [n for n in names_all if n in ("WingRootRib", "Rib", "Rib001", "WingTipRib")]
check("new wing: exactly two ribs, root (emplanture) and tip (saumon)",
      rib_objs == ["WingRootRib", "Rib"] and tip_label == "WingTipRib", {"rib objects": rib_objs, "tip label": tip_label})
check("new wing: first panel = segment 0 of those sketches, with root rib and tip rib",
      len(panels) == 1 and chords == [200.0, 100.0] and labels == ["WingLeadingEdge", "WingPath", "WingTrailingEdge"] and reads and not inv,
      {"panels": panels, "chords": chords, "sketches": labels, "panel reads segment 0 of them": reads, "invalid": inv})
check("new wing: usable right after creation (tip rib has a shape, panel lofted, nothing left touched)",
      right_after["tip rib shape"] and right_after["panel faces"] == 2 and not right_after["touched"], right_after)
check("new wing: the path coincides with the leading edge (same line, root nose to tip nose)", path_on_le, {"path": path_ends, "leading edge": le_ends})
check("new wing: workbench unchanged, Wing selected", wb_before == wb_after and sel == ["Wing"], {"before": wb_before, "after": wb_after, "selection": sel})
check("second panel is chained: its root rib is the tip rib of the first (3 ribs, not 4)",
      len(panels2) == 2 and ribs2 == ["WingRootRib", "Rib", "Rib001"] and chained and not inv2 and not dup,
      {"panels": panels2, "rib objects": ribs2, "chained": chained, "invalid": inv2})

# 6. ribs follow the leading / trailing edge lines (also after save and reload)
with quiet():
    import Part, tempfile
    V = FreeCAD.Vector
    def ribs_of(doc):
        p = doc.getObject("WingPanel0")
        return [(round(float(r.Chord), 2), tuple(round(c, 2) for c in r.Placement.Base)) for r in p.Ribs]
    d = FreeCAD.newDocument("follow")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    created = ribs_of(d)
    d.getObject("WingLeadingEdge").Geometry = [Part.LineSegment(V(10, 0, 0), V(60, 500, 0))]       # edit the LE sketch (same span as the path)
    d.getObject("WingTrailingEdge").Geometry = [Part.LineSegment(V(250, 0, 0), V(180, 500, 0))]    # edit the TE sketch
    d.recompute()
    moved = ribs_of(d)
    stable = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    inv_a = [o.Name for o in d.Objects if "Invalid" in o.State]
    f = os.path.join(tempfile.mkdtemp(), "follow.FCStd"); d.saveAs(f); FreeCAD.closeDocument(d.Name)
    d2 = FreeCAD.openDocument(f); d2.recompute()
    reloaded = ribs_of(d2)
    d2.getObject("WingLeadingEdge").Geometry = [Part.LineSegment(V(0, 0, 0), V(30, 500, 0))]
    d2.getObject("WingTrailingEdge").Geometry = [Part.LineSegment(V(200, 0, 0), V(130, 500, 0))]
    d2.recompute()
    moved_again = ribs_of(d2)
    inv_b = [o.Name for o in d2.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d2.Name)
check("ribs follow the leading / trailing edge sketches (root and tip move and resize)",
      created == [(200.0, (0.0, 0.0, 0.0)), (100.0, (0.0, 500.0, 0.0))]
      and moved == [(240.0, (10.0, 0.0, 0.0)), (120.0, (60.0, 500.0, 0.0))] and not stable and not inv_a,
      {"created": created, "moved": moved, "touched": stable, "invalid": inv_a})
check("ribs still follow after save and reload",
      reloaded == moved and moved_again == [(200.0, (0.0, 0.0, 0.0)), (100.0, (30.0, 500.0, 0.0))] and not inv_b,
      {"reloaded": reloaded, "moved_again": moved_again, "invalid": inv_b})

# 7. editing only the leading edge sketch (the GUI way: edit mode, then leave it)
with quiet():
    d = FreeCAD.newDocument("leonly")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    gd = FreeCADGui.getDocument(d.Name)
    def tip():
        r = d.getObject("WingPanel0").Ribs[-1]
        return round(float(r.Chord), 2), tuple(round(c, 1) for c in r.Placement.Base)
    def edit_le(end):
        le = d.getObject("WingLeadingEdge")
        gd.setEdit(le.Name); le.Geometry = [Part.LineSegment(V(0, 0, 0), V(*end))]; gd.resetEdit()
    edit_le((60, 500, 0)); shifted = tip()          # tip moved sideways: TE at 100, LE at 60 -> 40
    edit_le((15, 400, 0)); shorter = tip()          # LE ends before the path: continued (x = 18.75 at y = 500); TE x = 100 -> 81.25
    edit_le((0, 500, 0))
    pa = d.getObject("WingPath"); g = list(pa.Geometry)
    g[0] = Part.LineSegment(g[0].StartPoint, V(600, 0, 0)); pa.Geometry = g; d.recompute()
    beyond = tip()                                  # path longer than both edges: both continued at y = 600 (LE x = 0, TE x = 80)
    inv = [o.Name for o in d.Objects if "Invalid" in o.State]
    touched = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
check("leading edge edited alone / path lengthened: tip chord and position recomputed at once; stations stay on the path, the edges are read (and continued if short) at that span",
      shifted == (40.0, (60.0, 500.0, 0.0)) and shorter == (81.25, (18.8, 500.0, 0.0))
      and beyond == (80.0, (0.0, 600.0, 0.0)) and not inv and not touched,
      {"sideways": shifted, "leading edge shorter than the path": shorter, "path longer than both edges": beyond, "invalid": inv, "touched": touched})

# 8. chained panels: shared tip rib moves once, survives a rebuild, survives save/reload
with quiet():
    d = FreeCAD.newDocument("chainverify")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wing = d.getObject("Wing"); gd = FreeCADGui.getDocument(d.Name)
    def press():
        FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wing)
        _P.CommandWPanel().Activated(); d.recompute()
    press(); press()
    def rows():
        return [[(r.Name, round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in wing.WingPanels]
    three = rows()
    le0 = d.getObject("WingLeadingEdge"); gd.setEdit(le0.Name)
    geo = list(le0.Geometry); geo[0] = Part.LineSegment(geo[0].StartPoint, V(60, 500, 0))
    le0.Geometry = geo; gd.resetEdit()          # the junction of segment 1 follows (coincident)
    moved = rows()
    wing.WingPanels[0].Items = 3; d.recompute()
    rebuilt = rows()
    ribs_all = [o.Name for o in d.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib"]
    base_ok = wing.WingPanels[1].Base is wing.WingPanels[0].Ribs[-1]
    inv = [o.Name for o in d.Objects if "Invalid" in o.State]; tch = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    f = os.path.join(tempfile.mkdtemp(), "chain.FCStd"); d.saveAs(f); FreeCAD.closeDocument(d.Name)
    d2 = FreeCAD.openDocument(f); d2.recompute(); wing2 = d2.getObject("Wing")
    same_after_reload = [[(r.Name, round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in wing2.WingPanels] == rebuilt
    inv2 = [o.Name for o in d2.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d2.Name)
check("chained panels: 3 panels share their tip ribs (4 rib objects)",
      [len(x) for x in three] == [2, 2, 2] and three[0][-1] == three[1][0] and three[1][-1] == three[2][0], three)
check("chained panels: moving a tip moves the shared rib for both panels, nothing touched",
      moved[0][-1] == moved[1][0] == ("Rib", 40.0, (60.0, 500.0, 0.0)) and not tch and not inv, {"moved": moved, "touched": tch, "invalid": inv})
check("chained panels: rebuilding a panel keeps and reuses the shared rib",
      base_ok and rebuilt[0][-1][0] == "Rib" and rebuilt[1][0][0] == "Rib" and len(ribs_all) == 5 and not inv, {"ribs": ribs_all, "rebuilt": rebuilt})
check("chained panels: identical after save and reload", same_after_reload and not inv2, {"invalid": inv2})

# 9. root rib of a chained panel: shown in the panel, shared with the previous tip or its own
with quiet():
    from airplanedesign.paths import PROFILE_DIR
    d = FreeCAD.newDocument("rootshare")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wing = d.getObject("Wing")
    for _ in range(2):
        FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wing)
        _P.CommandWPanel().Activated(); d.recompute()
    p0, p1, p2 = wing.WingPanels
    shown = p1.Base.Name in [c.Name for c in p1.ViewObject.Proxy.claimChildren()]
    shared_ok = p1.RootRibShared and p1.Base is p0.Ribs[-1] and p1.OwnRootRib is None
    tip1 = p1.Ribs[-1]
    p1.RootRibShared = False; d.recompute()
    own = p1.Base
    own_ok = (own is not p0.Ribs[-1] and p1.OwnRootRib is own and p1.Ribs[0] is own
              and abs(float(own.Chord) - float(p0.Ribs[-1].Chord)) < 1e-6
              and own.Placement.Base.distanceToPoint(p0.Ribs[-1].Placement.Base) < 1e-6)
    chain_ok = p1.Ribs[-1] is tip1 and p2.Base is tip1
    own.RibProfil = os.path.join(PROFILE_DIR, "e205.dat"); d.recompute()
    independent = os.path.basename(own.RibProfil) == "e205.dat" and os.path.basename(p0.Ribs[-1].RibProfil) == "naca2412.dat"
    inv_own = [o.Name for o in d.Objects if "Invalid" in o.State]; tch_own = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    n_own = len([o for o in d.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib"])
    f = os.path.join(tempfile.mkdtemp(), "rootshare.FCStd"); d.saveAs(f); FreeCAD.closeDocument(d.Name)
    d2 = FreeCAD.openDocument(f); d2.recompute(); w2 = d2.getObject("Wing")
    reload_ok = (not w2.WingPanels[1].RootRibShared and w2.WingPanels[1].Base is w2.WingPanels[1].OwnRootRib
                 and os.path.basename(w2.WingPanels[1].Base.RibProfil) == "e205.dat" and not [o.Name for o in d2.Objects if "Invalid" in o.State])
    w2.WingPanels[1].RootRibShared = True; d2.recompute()
    back_ok = (w2.WingPanels[1].Base is w2.WingPanels[0].Ribs[-1] and w2.WingPanels[1].OwnRootRib is None
               and len([o for o in d2.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib"]) == n_own - 1
               and not [o.Name for o in d2.Objects if "Invalid" in o.State])
    FreeCAD.closeDocument(d2.Name)
check("chained panel: root rib is shown in the panel and shared with the previous tip by default", shown and shared_ok, {"shown": shown, "shared": shared_ok})
check("chained panel: RootRibShared off gives an identical rib of its own, the chain keeps its tip",
      own_ok and chain_ok and not inv_own and not tch_own, {"own rib": own_ok, "chain": chain_ok, "invalid": inv_own, "touched": tch_own})
check("chained panel: the own root rib is editable independently of the previous tip", independent)
check("chained panel: own root rib survives save/reload; sharing again removes it", reload_ok and back_ok, {"reload": reload_ok, "back to shared": back_ok})

# 10. phase 9, step 1: a panel can read segment i of wing-level leading edge / trailing edge / path sketches
with quiet():
    from airplanedesign.modules.airPlaneWing.wpanelObject import WingPanel as _WingPanel
    import airplanedesign.modules.airPlaneRib.airPlaneRib as _R
    d = FreeCAD.newDocument("segments")
    def sk(name, segs):
        o = d.addObject("Sketcher::SketchObject", name)
        for a, b in segs: o.addGeometry(Part.LineSegment(V(*a), V(*b)), False)
        return o
    # the second leading-edge segment is drawn backwards on purpose
    le = sk("LE", [((0, 0, 0), (20, 500, 0)), ((60, 1000, 0), (20, 500, 0))])
    te = sk("TE", [((200, 0, 0), (120, 500, 0)), ((120, 500, 0), (140, 1000, 0))])
    pa = sk("PA", [((0, 0, 0), (0, 500, 0)), ((0, 500, 0), (0, 1000, 0))])
    d.recompute()
    seg_panels = []
    for i in (0, 1):
        b = d.addObject("Part::FeaturePython", "B%d" % i)
        _R.WingRib(b, os.path.join(PROFILE_DIR, "naca", "naca2412.dat"), False, 0, 200.0, 0, 0, 0, 0, 0, 0); _R.ViewProviderWingRib(b.ViewObject)
        pn = d.addObject("Part::FeaturePython", "P%d" % i)
        _WingPanel(pn, b, pa, None, le, te, 200, 100, 100, 0, 0, items=2); pn.Segment = i
        seg_panels.append(pn)
    d.recompute()
    def rows(): return [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in seg_panels]
    seg_rows = rows()
    le.Geometry = [Part.LineSegment(V(0, 0, 0), V(50, 500, 0)), Part.LineSegment(V(50, 500, 0), V(60, 1000, 0))]
    te.Geometry = [Part.LineSegment(V(200, 0, 0), V(150, 500, 0)), Part.LineSegment(V(150, 500, 0), V(140, 1000, 0))]
    d.recompute()
    moved_rows = rows()
    seg_touched = [o.Name for o in d.Objects if "Touched" in o.State]; seg_invalid = [o.Name for o in d.Objects if "Invalid" in o.State]
    seg_panels[1].Segment = 5; d.recompute()
    missing_msg = seg_panels[1].getStatusString()
    FreeCAD.closeDocument(d.Name)
check("panels read segment i of single leading edge / trailing edge / path sketches (any drawing direction)",
      seg_rows == [[(200.0, (0.0, 0.0, 0.0)), (100.0, (20.0, 500.0, 0.0))], [(100.0, (20.0, 500.0, 0.0)), (80.0, (60.0, 1000.0, 0.0))]], seg_rows)
check("moving the junction point in the sketches moves both adjacent panels together",
      moved_rows[0][-1] == moved_rows[1][0] == (100.0, (50.0, 500.0, 0.0)) and not seg_touched and not seg_invalid, {"rows": moved_rows, "touched": seg_touched, "invalid": seg_invalid})
check("a missing segment is reported clearly", "segment 5" in missing_msg and "missing" in missing_msg, missing_msg)

# 11. phase 9, step 3: adding a panel adds a joined segment to the three sketches
with quiet():
    d = FreeCAD.newDocument("addsegments")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wing = d.getObject("Wing"); gd = FreeCADGui.getDocument(d.Name)
    for _ in range(2):
        FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wing)
        _P.CommandWPanel().Activated(); d.recompute()
    sketches = (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)
    counts = [len(sk.Geometry) for sk in sketches]
    joins = [sorted((c.First, c.FirstPos, c.Second, c.SecondPos) for c in sk.Constraints if c.Type == "Coincident") for sk in sketches]
    only_three = len([o for o in d.Objects if o.TypeId == "Sketcher::SketchObject"]) == 3
    segments = [int(p.Segment) for p in wing.WingPanels]
    ribs_before = [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in wing.WingPanels]
    le = wing.LeadingEdgeSketch
    gd.setEdit(le.Name)
    geo = list(le.Geometry); geo[0] = Part.LineSegment(geo[0].StartPoint, V(70, 500, 0)); le.Geometry = geo
    gd.resetEdit(); d.recompute()
    g = le.Geometry
    joined_after = (g[0].EndPoint - g[1].StartPoint).Length < 1e-6 and (g[1].EndPoint - g[2].StartPoint).Length < 1e-6
    ribs_after = [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in wing.WingPanels]
    inv = [o.Name for o in d.Objects if "Invalid" in o.State]; tch = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    f = os.path.join(tempfile.mkdtemp(), "segments.FCStd"); d.saveAs(f); FreeCAD.closeDocument(d.Name)
    d2 = FreeCAD.openDocument(f); d2.recompute(); w2 = d2.getObject("Wing")
    reload_ribs = [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in w2.WingPanels]
    inv2 = [o.Name for o in d2.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d2.Name)
check("adding panels adds joined segments to the three sketches (no per-panel sketches)",
      counts == [3, 3, 3] and all(j == [(0, 2, 1, 1), (1, 2, 2, 1)] for j in joins) and only_three and segments == [0, 1, 2],
      {"segments per sketch": counts, "joins": joins[1], "3 sketch objects only": only_three, "Segment": segments})
check("editing one segment of the leading edge: the joined segment follows and both panels use the same junction rib",
      joined_after and ribs_after[0][-1] == ribs_after[1][0] == (30.0, (70.0, 500.0, 0.0)) and ribs_after[1][-1] == ribs_after[2][0] and not inv and not tch,
      {"before": ribs_before, "after": ribs_after, "invalid": inv, "touched": tch})
check("single-sketch wing with 3 panels is identical after save and reload", reload_ribs == ribs_after and not inv2, {"invalid": inv2})

# 12. phase 9, step 4: a bend of the path -> the junction rib follows the bisector, and stays one rib
with quiet():
    import math
    d = FreeCAD.newDocument("kink")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wing = d.getObject("Wing")
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wing)
    _P.CommandWPanel().Activated(); d.recompute()
    g = list(wing.PathSketch.Geometry); g[1] = Part.LineSegment(g[1].StartPoint, V(1000, 200, 0))   # sketch x = span, y = height
    wing.PathSketch.Geometry = g; d.recompute()
    angles = [[round(math.degrees(r.Placement.Rotation.Angle), 1) for r in p.Ribs] for p in wing.WingPanels]
    heights = [[round(r.Placement.Base.z, 1) for r in p.Ribs] for p in wing.WingPanels]
    one_rib = wing.WingPanels[0].Ribs[-1] is wing.WingPanels[1].Ribs[0]
    names_before = sorted(o.Name for o in d.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib")
    wing.WingPanels[1].Items = 3; d.recompute(); wing.WingPanels[1].Items = 2; d.recompute()
    names_after = sorted(o.Name for o in d.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib")
    inv = [o.Name for o in d.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d.Name)
check("dihedral: path in the YZ plane, second segment rising 200 over 500 -> tip height 200, ribs tilted 10.9 deg at the junction (bisector) and 21.8 deg at the tip; junction stays one shared rib after a rebuild",
      angles == [[0.0, 10.9], [10.9, 21.8]] and heights == [[0.0, 0.0], [0.0, 200.0]] and one_rib and names_before == names_after and not inv,
      {"angles": angles, "heights": heights, "shared": one_rib, "ribs": (names_before, names_after), "invalid": inv})

# 13. phase 9, step 4: convert an existing wing (one sketch per curve and panel) to single sketches
with quiet():
    import airplanedesign.modules.airPlaneWing.wingConvert as _CV
    import airplanedesign.modules.airPlaneWing.wpanelCommand as _PC
    import airplanedesign.modules.airPlaneWing.airPlaneWing as _AW
    d = FreeCAD.newDocument("legacywing")
    lw = d.addObject("Part::FeaturePython", "Wing"); _AW.Wing(lw, []); _AW.ViewProviderWing(lw.ViewObject)
    rr = d.addObject("Part::FeaturePython", "Root")
    _R.WingRib(rr, os.path.join(PROFILE_DIR, "naca", "naca2412.dat"), False, 0, 200.0, 0, 0, 0, 0, 0, 0); _R.ViewProviderWingRib(rr.ViewObject)
    lw.RootRib = rr
    sys.path.insert(0, BASE + "/tests/freecad")
    import legacy_wing as _LW
    lp = d.addObject("Sketcher::SketchObject", "P")
    lp.addGeometry(Part.LineSegment(V(0, 0, 0), V(0, 500, 0)), False); lp.addGeometry(Part.LineSegment(V(0, 500, 0), V(0, 1000, 0)), False)
    le_ = d.addObject("Sketcher::SketchObject", "E")
    for a, b in (((0, 0), (20, 500)), ((20, 500), (40, 1000)), ((200, 0), (120, 500)), ((120, 500), (90, 1000))):
        le_.addGeometry(Part.LineSegment(V(a[0], a[1], 0), V(b[0], b[1], 0)), False)
    d.recompute()
    _LW.build_legacy_panels(lw, rr, lp, le_, items=2); d.recompute()   # two panels, one sketch per curve and panel
    def lrows(): return [[(r.Name, round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in lw.WingPanels]
    legacy_rows = lrows(); legacy_segments = [int(p.Segment) for p in lw.WingPanels]
    n_obj = len(d.Objects)
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(lw)
    _PC.CommandWPanel().Activated()                                 # the panel button asks to convert, creates nothing
    button_refused = len(d.Objects) == n_obj and len(lw.WingPanels) == 2
    _CV.convertWingToSketches(lw)
    converted_rows = lrows(); new_segments = [int(p.Segment) for p in lw.WingPanels]
    joined = [(c.First, c.FirstPos, c.Second, c.SecondPos) for c in lw.LeadingEdgeSketch.Constraints]
    counts = [len(sk.Geometry) for sk in (lw.PathSketch, lw.LeadingEdgeSketch, lw.TrailingEdgeSketch)]
    inv_c = [o.Name for o in d.Objects if "Invalid" in o.State]; tch_c = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(lw)
    _PC.CommandWPanel().Activated(); d.recompute()                 # now appends a segment
    third = (len(lw.WingPanels), [len(sk.Geometry) for sk in (lw.PathSketch, lw.LeadingEdgeSketch, lw.TrailingEdgeSketch)])
    FreeCAD.closeDocument(d.Name)
    # refusals leave the document untouched
    refuse = {}
    for fname, wname in (("HawkerTempest2-complete.FCStd", "Wing001"), ("Plane-example.FCStd", "Wing")):
        dd = FreeCAD.openDocument(os.path.join(BASE, "examples", fname)); ww = dd.getObject(wname)
        n_before = len(dd.Objects)
        try:
            _CV.convertWingToSketches(ww); refuse[wname] = "converted?"
        except _CV.ConversionError as e:
            refuse[wname] = (str(e), len(dd.Objects) == n_before)
        FreeCAD.closeDocument(dd.Name)
check("the panel button refuses a wing made before the single-sketch release (asks to convert it)", button_refused)
check("convert a wing: same ribs and values, panels read segments 0 and 1 of three sketches joined by a coincident constraint",
      converted_rows == legacy_rows and legacy_segments == [-1, -1] and new_segments == [0, 1] and counts == [2, 2, 2] and joined == [(0, 2, 1, 1)] and not inv_c and not tch_c,
      {"before": legacy_rows, "after": converted_rows, "segments": new_segments, "counts": counts, "joins": joined, "invalid": inv_c, "touched": tch_c})
check("after conversion the panel button adds a segment (3 panels, 3 segments per sketch)", third == (3, [3, 3, 3]), third)
check("a wing that cannot be converted is refused with a reason and left untouched",
      refuse["Wing001"][1] is True and "contiguous" in refuse["Wing001"][0] and refuse["Wing"][1] is True and "not a curved panel" in refuse["Wing"][0], refuse)

# 14. phase 9, step 5: insert a panel by cutting one in two (same logic as headless_panel_split.py)
with quiet():
    import airplanedesign.modules.airPlaneWing.panelSplit as _PS
    d = FreeCAD.newDocument("splitcheck")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wing = d.getObject("Wing")
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wing)
    _P.CommandWPanel().Activated(); d.recompute()
    split_before = [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in wing.WingPanels]
    _PS.splitPanel(wing.WingPanels[0])
    split_after = [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in wing.WingPanels]
    split_segments = [int(p.Segment) for p in wing.WingPanels]
    split_counts = [len(sk.Geometry) for sk in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)]
    split_ribs = sorted(o.Name for o in d.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib")
    split_inv = [o.Name for o in d.Objects if "Invalid" in o.State]; split_tch = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
check("insert a panel: cutting the first panel of two gives 3 panels, one new rib halfway, outer ribs unchanged",
      split_after == [[split_before[0][0], (150.0, (0.0, 250.0, 0.0))], [(150.0, (0.0, 250.0, 0.0)), split_before[0][1]], split_before[1]]
      and split_segments == [0, 1, 2] and split_counts == [3, 3, 3] and len(split_ribs) == 4 and not split_inv and not split_tch,
      {"before": split_before, "after": split_after, "segments": split_segments, "sketch segments": split_counts, "ribs": split_ribs, "invalid": split_inv, "touched": split_tch})

# 15. the wing sits on its path: dragging a path segment up and shorter keeps every rib on the line
with quiet():
    d = FreeCAD.newDocument("onpath")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wing = d.getObject("Wing")
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wing)
    _P.CommandWPanel().Activated(); d.recompute()
    g = list(wing.PathSketch.Geometry); g[1] = Part.LineSegment(g[1].StartPoint, V(951.7, 163.3, 0))   # up, and 48 mm shorter in span
    wing.PathSketch.Geometry = g; d.recompute()
    ribs_ = [r for p in wing.WingPanels for r in p.Ribs]
    off = [round(Part.Vertex(r.Placement.Base).distToShape(wing.PathSketch.Shape)[0], 4) for r in ribs_]
    tip = ribs_[-1]
    tip_row = (round(float(tip.Chord), 1), tuple(round(c, 1) for c in tip.Placement.Base))
    on_inv = [o.Name for o in d.Objects if "Invalid" in o.State]; on_tch = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
check("the wing sits on its path: every rib origin is on the line after a segment is dragged up and shorter (tip at the path end, chord read at that span)",
      max(off) < 1e-3 and tip_row == (54.8, (0.0, 951.7, 163.3)) and not on_inv and not on_tch,
      {"distance of the rib origins to the path": off, "tip": tip_row, "invalid": on_inv, "touched": on_tch})

# 16. intermediate ribs per panel: IntermediateRibs <-> Items, working distribution
with quiet():
    d = FreeCAD.newDocument("interribs")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    pn = d.getObject("Wing").WingPanels[0]
    def ys_(): return [round(float(r.Placement.Base.y), 1) for r in pn.Ribs]
    out = {"new": (int(pn.IntermediateRibs), float(pn.Items), ys_())}
    pn.IntermediateRibs = 3; d.recompute(); out["3"] = (float(pn.Items), ys_())
    pn.Items = 4; d.recompute(); out["items4"] = (int(pn.IntermediateRibs), ys_())
    pn.IntermediateRibs = 4; pn.Distribution = "parabolic"; d.recompute(); out["parabolic"] = ys_()
    pn.DistributionReverse = True; d.recompute(); out["parabolic reversed"] = ys_()
    pn.Distribution = "linear"; pn.DistributionReverse = False; d.recompute(); out["linear again"] = ys_()
    inv_ = [o.Name for o in d.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d.Name)
check("intermediate ribs: IntermediateRibs and Items follow each other, the distribution spaces the ribs (linear unchanged)",
      out["new"] == (0, 2.0, [0.0, 500.0]) and out["3"] == (5.0, [0.0, 125.0, 250.0, 375.0, 500.0])
      and out["items4"] == (2, [0.0, 166.7, 333.3, 500.0])
      and out["parabolic"] == [0.0, 20.0, 80.0, 180.0, 320.0, 500.0]
      and out["parabolic reversed"] == [0.0, 180.0, 320.0, 420.0, 480.0, 500.0]
      and out["linear again"] == [0.0, 100.0, 200.0, 300.0, 400.0, 500.0] and not inv_, out)

# 17. changing the number of intermediate ribs keeps the existing rib objects (and the chain)
with quiet():
    d = FreeCAD.newDocument("interkeep")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wg = d.getObject("Wing")
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wg)
    _P.CommandWPanel().Activated(); d.recompute()
    p0, p1 = wg.WingPanels
    p0.IntermediateRibs = 2; d.recompute()
    first = [r.Name for r in p0.Ribs]; tip0 = p0.Ribs[-1].Name; p1_root = p1.Ribs[0].Name; p1_names = [r.Name for r in p1.Ribs]
    p0.IntermediateRibs = 4; d.recompute()
    more = [r.Name for r in p0.Ribs]
    p0.IntermediateRibs = 1; d.recompute()
    less = [r.Name for r in p0.Ribs]
    labels = [r.Label for r in p0.Ribs[1:-1]]
    chain = (p0.Ribs[-1].Name == tip0 == p1.Ribs[0].Name == p1_root) and [r.Name for r in p1.Ribs] == p1_names
    ys_ = [round(float(r.Placement.Base.y), 1) for r in p0.Ribs]
    inv_ = [o.Name for o in d.Objects if "Invalid" in o.State]; tch_ = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
check("intermediate ribs: changing their number keeps the existing rib objects, the shared tip rib and the next panel untouched, readable labels",
      set(first[1:-1]) <= set(more) and set(less[1:-1]) <= set(first[1:-1]) and chain and labels == ["WingPanel0 rib 1"]
      and ys_ == [0.0, 250.0, 500.0] and not inv_ and not tch_,
      {"first": first, "more": more, "less": less, "chain": chain, "labels": labels, "y": ys_, "invalid": inv_, "touched": tch_})

# 18. ribs per section: the command function, the cut rule, the default
with quiet():
    import airplanedesign.modules.airPlaneWing.panelRibs as _RS
    import airplanedesign.modules.airPlaneWing.panelSplit as _S
    d = FreeCAD.newDocument("sections")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wg = d.getObject("Wing")
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wg)
    _P.CommandWPanel().Activated(); d.recompute()
    p0, p1 = wg.WingPanels
    _RS.setRibsPerSection(_RS.panelsOf([wg]), 2)                 # the whole wing
    wing_all = [int(p.IntermediateRibs) for p in wg.WingPanels]
    _RS.setRibsPerSection(_RS.panelsOf([p1]), 4)                 # one panel
    one = [int(p.IntermediateRibs) for p in wg.WingPanels]
    try:
        _RS.setRibsPerSection([p0], 999); refused = False
    except _RS.RibsError:
        refused = True
    _RS.setRibsPerSection([p0], 3)
    new = _S.splitPanel(p0)                                       # 3 intermediate: junction + 1 + 1
    cut3 = [int(p.IntermediateRibs) for p in wg.WingPanels]; ribs3 = [len(p.Ribs) for p in wg.WingPanels]
    _RS.setRibsPerSection([new], 0)
    new2 = _S.splitPanel(new)                                     # 0 intermediate stays 0 / 0
    cut0 = [int(p.IntermediateRibs) for p in wg.WingPanels]
    shared = all(wg.WingPanels[i].Ribs[-1] is wg.WingPanels[i + 1].Ribs[0] for i in range(len(wg.WingPanels) - 1))
    inv_ = [o.Name for o in d.Objects if "Invalid" in o.State]; tch_ = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
check("ribs per section: whole wing / one panel / refused above the limit; cutting a panel shares its intermediate ribs (3 -> 1+junction+1, 0 -> 0+0), junctions shared",
      wing_all == [2, 2] and one == [2, 4] and refused and cut3 == [1, 1, 4] and ribs3 == [3, 3, 6]
      and cut0 == [0, 0, 1, 4] and shared and not inv_ and not tch_,
      {"whole wing": wing_all, "one panel": one, "refused": refused, "cut 3": cut3, "ribs after cut": ribs3, "cut 0": cut0, "shared": shared, "invalid": inv_, "touched": tch_})

# 19. elliptic trailing edge: chords follow the analytic ellipse, the tip keeps a minimum chord
with quiet():
    import math as _m
    d = FreeCAD.newDocument("ellipse")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wg = d.getObject("Wing"); pn = wg.WingPanels[0]
    wg.TrailingEdgeSketch.Geometry = [Part.ArcOfEllipse(Part.Ellipse(V(0, 500, 0), V(200, 0, 0), V(0, 0, 0)), 0.0, _m.pi / 2)]
    pn.IntermediateRibs = 4; d.recompute()
    got = [(round(float(r.Placement.Base.y)), round(float(r.Chord), 1)) for r in pn.Ribs]
    expected = [(y, round(200 * _m.sqrt(max(0.0, 1 - (y / 500.0) ** 2)), 1)) for y in (0, 100, 200, 300, 400)]
    tip_default = round(float(pn.Ribs[-1].Chord), 2)
    pn.MinTipChord = 10; d.recompute(); tip_set = round(float(pn.Ribs[-1].Chord), 2)
    loft_ok = pn.Shape.isValid() and len(pn.Shape.Faces) == 2
    inv_ = [o.Name for o in d.Objects if "Invalid" in o.State]; tch_ = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
check("elliptic trailing edge: rib chords = c0*sqrt(1-(y/b)^2) (0.1 mm), the tip chord is floored (auto 1 % of the root chord = 2 mm, or MinTipChord)",
      got[:-1] == expected and got[-1] == (500, 2.0) and tip_default == 2.0 and tip_set == 10.0 and loft_ok and not inv_ and not tch_,
      {"ribs": got, "expected": expected, "tip auto": tip_default, "tip MinTipChord=10": tip_set, "loft": loft_ok, "invalid": inv_, "touched": tch_})

# 20. elliptic edge through the structure commands: insert (cut), append, convert
with quiet():
    import math as _m
    import airplanedesign.modules.airPlaneWing.panelSplit as _S2
    import airplanedesign.modules.airPlaneWing.wpanelCommand as _PC2
    import airplanedesign.modules.airPlaneWing.wingConvert as _CV2
    import airplanedesign.modules.airPlaneWing.airPlaneWing as _AW2
    ell = lambda: Part.ArcOfEllipse(Part.Ellipse(V(0, 500, 0), V(200, 0, 0), V(0, 0, 0)), 0.0, _m.pi / 2)
    d = FreeCAD.newDocument("ellstruct")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wg = d.getObject("Wing"); pn = wg.WingPanels[0]
    wg.TrailingEdgeSketch.Geometry = [ell()]; d.recompute()
    _S2.splitPanel(pn)                                             # cut the elliptic panel in two
    te = wg.TrailingEdgeSketch
    cut_rows = [[(round(float(r.Chord), 1), round(r.Placement.Base.y, 1)) for r in q.Ribs] for q in wg.WingPanels]
    cut_geo = [type(g).__name__ for g in te.Geometry]
    cut_points = [tuple(round(c, 1) for c in e.valueAt(e.FirstParameter)) for e in te.Shape.Edges]
    halves_equal = abs(sum(e.Length for e in te.Shape.Edges) - 575.3) < 0.5   # the two arcs make up the whole arc
    _PC2.appendSegmentPanel(wg); d.recompute()                      # one more panel after the tip
    appended = len(wg.WingPanels); app_joins = len(te.Constraints)
    inv_a = [o.Name for o in d.Objects if "Invalid" in o.State]; tch_a = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
    # convert a one-sketch-per-panel wing whose trailing edge is an elliptic arc
    d = FreeCAD.newDocument("ellconv")
    lw = d.addObject("Part::FeaturePython", "Wing"); _AW2.Wing(lw, []); _AW2.ViewProviderWing(lw.ViewObject)
    rr = d.addObject("Part::FeaturePython", "Root")
    _R.WingRib(rr, os.path.join(PROFILE_DIR, "naca", "naca2412.dat"), False, 0, 200.0, 0, 0, 0, 0, 0, 0); _R.ViewProviderWingRib(rr.ViewObject)
    lw.RootRib = rr
    lp = d.addObject("Sketcher::SketchObject", "P"); lp.addGeometry(Part.LineSegment(V(0, 0, 0), V(0, 500, 0)), False)
    le_ = d.addObject("Sketcher::SketchObject", "E"); le_.addGeometry(Part.LineSegment(V(-10, 0, 0), V(-10, 500, 0)), False); le_.addGeometry(ell(), False)
    d.recompute()
    import legacy_wing as _LW2
    _LW2.build_legacy_panels(lw, rr, lp, le_, items=3); d.recompute()
    rows_ = lambda: [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in q.Ribs] for q in lw.WingPanels]
    before_conv = rows_()
    try:
        _CV2.convertWingToSketches(lw); conv_err = None
    except Exception as exc:
        conv_err = str(exc)
    after_conv = rows_()
    conv_geo = [type(g).__name__ for g in lw.TrailingEdgeSketch.Geometry] if conv_err is None else None
    inv_c2 = [o.Name for o in d.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d.Name)
check("elliptic edge: insert cuts the arc in two arcs at the path station (chord = analytic, junction joined), append continues after the tip, convert keeps the arc and the ribs",
      cut_rows == [[(200.0, 0.0), (173.2, 250.0)], [(173.2, 250.0), (2.0, 500.0)]] and cut_geo == ["ArcOfEllipse", "ArcOfEllipse"]
      and cut_points[1] == (173.2, 250.0, 0.0) and halves_equal and appended == 3 and app_joins == 2 and not inv_a and not tch_a
      and conv_err is None and conv_geo == ["ArcOfEllipse"] and after_conv == before_conv and not inv_c2,
      {"cut ribs": cut_rows, "cut geometry": cut_geo, "junction": cut_points, "two arcs = the whole arc": halves_equal, "panels after append": appended,
       "TE joins": app_joins, "invalid": inv_a, "touched": tch_a, "convert error": conv_err, "converted geometry": conv_geo,
       "ribs before/after convert": (before_conv, after_conv), "invalid convert": inv_c2})

# 21. planform command: elliptic / elliptic edge / straight, and the elliptic-wing command
with quiet():
    import math as _m
    import airplanedesign.modules.airPlaneWing.planform as _PF
    d = FreeCAD.newDocument("planform")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wg = d.getObject("Wing")
    _P2 = _PC2
    _P2.appendSegmentPanel(wg); d.recompute()                       # two panels: 0..500..1000
    def prow(): return [[(round(r.Placement.Base.y), round(float(r.Chord), 1), round(r.Placement.Base.x, 1)) for r in q.Ribs] for q in wg.WingPanels]
    _PF.applyPlanform(wg, "elliptic", 3)
    ell_rows = prow()
    ell_ok = all(abs(c - max(_PF.chord_at(200.0, 1000.0, y), 2.0)) < 0.11 and abs(x - (50.0 - _PF.chord_at(200.0, 1000.0, y) / 4)) < 0.11 or (y == 1000)
                 for q in ell_rows for (y, c, x) in q)
    geo = ([type(g).__name__ for g in wg.LeadingEdgeSketch.Geometry], [type(g).__name__ for g in wg.TrailingEdgeSketch.Geometry])
    joins = (len(wg.LeadingEdgeSketch.Constraints), len(wg.TrailingEdgeSketch.Constraints))
    ribs_per = [len(q.Ribs) for q in wg.WingPanels]
    one_junction = wg.WingPanels[0].Ribs[-1] is wg.WingPanels[1].Ribs[0]
    area = 0.0                                                       # planform area by trapezoids over the ribs, vs pi*c0*b/4
    for q in wg.WingPanels:
        for r0, r1 in zip(q.Ribs[:-1], q.Ribs[1:]):
            area += (float(r0.Chord) + float(r1.Chord)) / 2 * (r1.Placement.Base.y - r0.Placement.Base.y)
    area_ref = _m.pi * 200.0 * 1000.0 / 4
    _PF.applyPlanform(wg, "straight")
    straight_geo = [type(g).__name__ for g in wg.TrailingEdgeSketch.Geometry]
    straight_rows = prow()
    _PF.applyPlanform(wg, "elliptic_te", 1)
    te_only = ([type(g).__name__ for g in wg.LeadingEdgeSketch.Geometry], [type(g).__name__ for g in wg.TrailingEdgeSketch.Geometry])
    te_chords = [[c for (_y, c, _x) in q] for q in prow()]
    inv_p = [o.Name for o in d.Objects if "Invalid" in o.State]; tch_p = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
    d = FreeCAD.newDocument("ellwing")
    FreeCADGui.Selection.clearSelection(); _PF.CommandEllipticWing().Activated()
    ew = d.getObject("Wing")
    new_rows = [[round(float(r.Chord), 1) for r in q.Ribs] for q in ew.WingPanels]
    inv_e = [o.Name for o in d.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d.Name)
check("planform command: elliptic wing = analytic chords and nose line (0.1 mm), area within 2 % of pi*c0*b/4, arcs joined, one junction rib; straight / elliptic trailing edge only; the elliptic-wing command",
      ell_ok and geo == (["ArcOfEllipse"] * 2, ["ArcOfEllipse"] * 2) and joins == (1, 1) and ribs_per == [5, 5] and one_junction
      and abs(area / area_ref - 1) < 0.02 and straight_geo == ["LineSegment"] * 2
      and te_only == (["LineSegment"] * 2, ["ArcOfEllipse"] * 2) and not inv_p and not tch_p
      and new_rows == [[200.0, 196.0, 183.3, 160.0, 120.0, 2.0]] and not inv_e,
      {"elliptic ribs": ell_rows, "geometry": geo, "joins": joins, "ribs per panel": ribs_per, "junction shared": one_junction,
       "area / (pi c0 b / 4)": round(area / area_ref, 4), "straight": straight_geo, "straight ribs": straight_rows, "te only": te_only, "te chords": te_chords,
       "elliptic wing chords": new_rows, "invalid": (inv_p, inv_e), "touched": tch_p})

# 22. the path (and the edges) are cut in coherence with the panels; the rebuild command
with quiet():
    import airplanedesign.modules.airPlaneWing.wingRepair as _WR
    d = FreeCAD.newDocument("coherent")
    FreeCADGui.Selection.clearSelection(); _W.CommandWing().Activated()
    wg = d.getObject("Wing")
    steps = {}
    steps["new wing"] = _WR.checkWing(wg)
    _PC2.appendSegmentPanel(wg); d.recompute(); steps["append"] = _WR.checkWing(wg)
    _S2.splitPanel(wg.WingPanels[0]); steps["insert"] = _WR.checkWing(wg)
    import airplanedesign.modules.airPlaneWing.planform as _PF2
    _PF2.applyPlanform(wg, "elliptic", 2); steps["planform"] = _WR.checkWing(wg)
    segs = [len(s.Geometry) for s in (wg.PathSketch, wg.LeadingEdgeSketch, wg.TrailingEdgeSketch)]
    n_panels = len(wg.WingPanels)
    before_r = [[round(float(r.Chord), 1) for r in q.Ribs] for q in wg.WingPanels]
    wg.PathSketch.deleteAllGeometry()
    wg.PathSketch.addGeometry(Part.LineSegment(V(0, 0, 0), V(1000, 0, 0)), False); wg.PathSketch.recompute()
    broken = [p for p, _m in _WR.checkWing(wg)]
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(wg)
    _WR.CommandRebuildSketches().Activated(); d.recompute()
    fixed = _WR.checkWing(wg)
    segs_after = [len(s.Geometry) for s in (wg.PathSketch, wg.LeadingEdgeSketch, wg.TrailingEdgeSketch)]
    ribs_same = [[round(float(r.Chord), 1) for r in q.Ribs] for q in wg.WingPanels] == before_r
    inv_w = [o.Name for o in d.Objects if "Invalid" in o.State]; tch_w = [o.Name for o in d.Objects if "Touched" in o.State and o.Name != "Wing"]
    FreeCAD.closeDocument(d.Name)
check("path and edges hold one segment per panel after create / append / insert / planform; a path cut wrongly is reported and rebuilt by the command, ribs unchanged",
      all(v == [] for v in steps.values()) and segs == [n_panels] * 3 and broken == ["PathSketch"]
      and fixed == [] and segs_after == [n_panels] * 3 and ribs_same and not inv_w and not tch_w,
      {"checks": steps, "segments": segs, "panels": n_panels, "broken": broken, "after repair": fixed, "segments after": segs_after, "ribs same": ribs_same, "invalid": inv_w, "touched": tch_w})

# 23. the wizard dialog: table, chained root chords, validation, preview, cancel
with quiet():
    from PySide import QtCore as _Qc, QtWidgets as _Qw
    import airplanedesign.modules.airPlaneWing.wizardDialog as _D2
    import airplanedesign.modules.airPlaneWing.airPlaneWingWizard as _Z2
    dlg = _D2.WizardDialog(store=type('NoStore', (), {'get': lambda self: None, 'set': lambda self, state: None})())
    ex = dlg.rows()
    start = (len(ex), ex[0]["root_chord"], ex[1]["root_chord"], dlg.error())
    readout0 = dlg.readout.text()
    items0 = len(dlg.scene.items())
    dlg.table.item(0, 2).setText("180")                               # tip chord of panel 1 ...
    chained = dlg.table.item(1, 1).text() == "180" and not (dlg.table.item(1, 1).flags() & _Qc.Qt.ItemIsEditable)   # ... is the root chord of panel 2
    first_free = bool(dlg.table.item(0, 1).flags() & _Qc.Qt.ItemIsEditable)
    dlg.addRow(); added = dlg.table.rowCount()
    dlg.table.setCurrentCell(added - 1, 0); dlg.removeRow(); removed = dlg.table.rowCount()
    dlg.table.item(1, 0).setText("abc"); err_text = dlg.error(); dlg.table.item(1, 0).setText("300")
    dlg.table.item(0, 3).setText("12,5"); comma = dlg.rows()[0]["sweep"] == "12.5"
    dlg.table.item(2, 6).setText("1.5"); err_ribs = dlg.error(); dlg.table.item(2, 6).setText("0")
    shown_error = "panel 3" in (err_ribs or "")
    box_calls = []
    _orig_warning = _Qw.QMessageBox.warning
    _Qw.QMessageBox.warning = staticmethod(lambda *a, **k: box_calls.append(a[-1]))
    dlg.table.item(1, 0).setText("-5"); dlg.accept(); stayed_open = dlg.result() == 0 and len(box_calls) == 1; dlg.table.item(1, 0).setText("300")
    _Qw.QMessageBox.warning = _orig_warning
    dlg.fillExample()
    spec = dlg.spec()
    spec_ok = len(spec["rows"]) == 3 and spec["profile"] == "NACA 2412" and spec["name"] == "Wing" and spec["planform"] is None
    # cancel: the command creates nothing
    d = FreeCAD.newDocument("wizcancel")
    FreeCADGui.Selection.clearSelection()
    n_before = len(d.Objects)
    _D2.WizardDialog.exec_ = lambda self: 0
    _Z2.CommandWingWizard().Activated()
    nothing = len(d.Objects) == n_before
    # a plane selected: the new wing hangs on it
    import airplanedesign.modules.airPlanePlane.airPlanePlane as _Pl
    _D2.WizardDialog.exec_ = lambda self: 1
    plane = d.addObject("Part::FeaturePython", "Plane"); _Pl.Plane(plane); 
    FreeCADGui.Selection.clearSelection(); FreeCADGui.Selection.addSelection(plane)
    _Z2.CommandWingWizard().Activated()
    hung = len(plane.Wings) == 1 and len(plane.Wings[0].WingPanels) == 3
    inv_dlg = [o.Name for o in d.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d.Name)
    dlg.close()
check("wizard dialog: example opens valid with chained root chords; edits follow; wrong cells reported (panel named) and refused on Create; decimal comma; add/remove; cancel creates nothing; a plane gets the wing",
      start == (3, "250", "200", None) and "Half span 900 mm" in readout0 and "3 panel(s), 7 rib(s)" in readout0 and items0 == 8
      and chained and first_free and added == 4 and removed == 3 and err_text and "panel 2" in err_text and comma and shown_error
      and stayed_open and spec_ok and nothing and hung and not inv_dlg,
      {"start": start, "readout": readout0, "scene items": items0, "chained": chained, "first root editable": first_free, "rows add/remove": (added, removed),
       "error": err_text, "comma": comma, "ribs error": err_ribs, "stayed open": stayed_open, "spec": spec_ok, "cancel": nothing, "plane": hung, "invalid": inv_dlg})

# 24. the wizard dialog, elliptical tab
with quiet():
    import math as _m2
    import airplanedesign.modules.airPlaneWing.wizardDialog as _D3
    import airplanedesign.modules.airPlaneWing.airPlaneWingWizard as _Z3
    import airplanedesign.modules.airPlaneWing.planform as _PF3
    dlg = _D3.WizardDialog(store=type('NoStore', (), {'get': lambda self: None, 'set': lambda self, state: None})())
    dlg.tabs.setCurrentIndex(1)
    dlg.panelsSpin.setValue(5); dlg.splitCombo.setCurrentIndex(1); dlg.ellRibsSpin.setValue(2); dlg.c0Spin.setValue(250.0); dlg.bSpin.setValue(1000.0)
    ell_readout = dlg.readout.text(); ell_items = len(dlg.scene.items()); ell_err = dlg.error()
    ell_spec = dlg.spec()
    spec_ok = ell_spec["planform"] == "elliptic" and len(ell_spec["rows"]) == 5 and abs(sum(r["span"] for r in ell_spec["rows"]) - 1000.0) < 1e-6
    spans = [r["span"] for r in ell_spec["rows"]]
    finer = spans == sorted(spans, reverse=True)
    dlg.shapeCombo.setCurrentIndex(1); te_spec = dlg.spec()
    shape_te = te_spec["planform"] == "elliptic_te" and all(abs(r["sweep"]) < 1e-9 for r in te_spec["rows"])      # leading edge straight
    dlg.shapeCombo.setCurrentIndex(0)
    dlg.useAsTable()
    as_table = dlg.tabs.currentIndex() == 0 and dlg.table.rowCount() == 5 and dlg.table.item(1, 1).text() == dlg.table.item(0, 2).text() and dlg.error() is None
    dlg.close()
    # the command with the elliptical tab: arcs, analytic chords
    d = FreeCAD.newDocument("wizell")
    FreeCADGui.Selection.clearSelection()
    def _ell_exec(self):
        self.tabs.setCurrentIndex(1); self.panelsSpin.setValue(3); self.ellRibsSpin.setValue(2); self.c0Spin.setValue(200.0); self.bSpin.setValue(900.0)
        return 1
    _D3.WizardDialog.exec_ = _ell_exec
    _Z3.CommandWingWizard().Activated()
    ew = next(o for o in d.Objects if hasattr(o, "WingPanels"))
    worst = max(abs(float(r.Chord) - max(_PF3.chord_at(200.0, 900.0, r.Placement.Base.y), 2.0)) for p in ew.WingPanels for r in p.Ribs)
    arcs = [type(g).__name__ for g in ew.TrailingEdgeSketch.Geometry]
    import airplanedesign.modules.airPlaneWing.wingRepair as _WR3
    coherent = _WR3.checkWing(ew) == []
    inv_e2 = [o.Name for o in d.Objects if "Invalid" in o.State]
    n_ell_panels = len(ew.WingPanels)
    FreeCAD.closeDocument(d.Name)
check("wizard dialog, elliptical tab: preview and read-out (ideal ellipse), spec with the planform, panels finer towards the tip, leading edge straight for the trailing-edge shape, use as a table, and the command builds an elliptic wing (analytic chords, arcs, coherent)",
      ell_err is None and "ideal ellipse" in ell_readout and ell_items > 10 and spec_ok and finer and shape_te and as_table
      and n_ell_panels == 3 and worst < 0.11 and arcs == ["ArcOfEllipse"] * 3 and coherent and not inv_e2,
      {"readout": ell_readout, "items": ell_items, "spec": spec_ok, "finer": finer, "te shape": shape_te, "as table": as_table,
       "panels": n_ell_panels, "worst chord error": worst, "edges": arcs, "coherent": coherent, "invalid": inv_e2})

# 25. task panels and the rib creation dialog: the quick fixes (phase 13.0)
with quiet():
    from PySide import QtWidgets as _Qw2
    from airplanedesign.modules.airPlaneRib.airPlaneDesignProfilUI import SelectObjectUI as _SOU
    from airplanedesign.modules.airPlanePlane.planeTaskPanel import PlaneTaskPanel as _PTP
    from airplanedesign.modules.airPlaneNacelle.nacelleTaskPanel import NacelleTaskPanel as _NTP
    buttons = {c.__name__: c.getStandardButtons(None) for c in (_SOU, _PTP, _NTP)}
    ui = _SOU(); ui.setupUi()
    v = {}
    v["empty"] = ui.validate()
    ui.on_treeView_clicked(ui.model.index(os.path.join(PROFILE_DIR, "naca"))); v["folder"] = ui.validate() if ui.filePath is None else "path set"
    for code in ("abc", "0000", "2400", "23000"):
        ui.form.NACANumber.setText(code); v[code] = ui.validate()
    ui.form.NACANumber.setText("2412"); ui.form.nacaNbrPoint.setValue(2); v["2 points"] = ui.validate()
    ui.form.nacaNbrPoint.setValue(50); v["2412 ok"] = ui.validate()
    ui.form.NACANumber.setText("")
    ui.on_treeView_clicked(ui.model.index(os.path.join(PROFILE_DIR, "naca", "naca2412.dat"))); v["dat ok"] = ui.validate()
    shown = []
    _orig = _Qw2.QMessageBox.warning
    _Qw2.QMessageBox.warning = staticmethod(lambda *a, **k: shown.append(a[-1]))
    ui.filePath = None; ui._tryAccept(); refused = len(shown) == 1 and ui.form.result() == 0
    _Qw2.QMessageBox.warning = _orig
    ui.form.close()
check("task panels return their buttons (PySide6); the creation dialog refuses empty / folder / bad NACA / 0000 / too few points and says why, accepts a valid choice",
      all(isinstance(b, int) and b > 0 for b in buttons.values())
      and v["empty"] and v["folder"] and v["abc"] and v["0000"] and v["2400"] and v["23000"] and v["2 points"]
      and v["2412 ok"] is None and v["dat ok"] is None and refused,
      {"buttons": buttons, "validate": v, "refused": refused})

# 26. the rib editor (phase 13.1): read, validate, apply to a rib / its panel / the wing, one undo step
with quiet():
    import io as _io2, contextlib as _cl2
    from PySide import QtWidgets as _Qw3
    import airplanedesign.modules.airPlaneRib.ribEditor as _RE
    import airplanedesign.modules.airPlaneRib.ribProfile as _RP
    import airplanedesign.modules.airPlaneWing.wizardBuild as _WB2
    from airplanedesign.modules.airPlaneRib.ribObject import WingRib as _WR2
    from airplanedesign.modules.airPlaneRib.ribViewProvider import ViewProviderWingRib as _VR2
    d = FreeCAD.newDocument("ribeditor")
    # a loose .dat rib and a wing with a NACA profile
    loose = d.addObject("Part::FeaturePython", "loose")
    _WR2(loose, os.path.join(PROFILE_DIR, "naca", "naca2412.dat"), False, 0, 100.0, 0, 0, 0, 1, 0, 0, 0, 2.0, True, False, False); _VR2(loose.ViewObject)
    wing = _WB2.buildWing(d, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412", name="EW")
    d.recompute()
    panels = list(wing.WingPanels); mid = panels[0].Ribs[1]
    ed = _RE.RibEditor(loose)
    first = (ed.nacaRadio.isChecked(), ed.datRadio.isChecked(), ed.thicknessSpin.value(), ed.error(), "Thickness 12.0" in ed.readout.text(), ed.profileList.count() >= 5, ed.chordSpin.isEnabled())
    # 1. switch the loose .dat rib to NACA 4412 / 30 points / finite TE, centred thickness
    ed.nacaRadio.setChecked(True); ed.nacaEdit.setText("4412"); ed.pointsSpin.setValue(30); ed.finiteBox.setChecked(True); ed.sideCombo.setCurrentText("centered"); ed.thicknessSpin.setValue(4.0); ed.chordSpin.setValue(140.0)
    live_readout = ed.readout.text()
    ok1 = ed.applyNow(); d.recompute()
    r1 = (loose.NacaProfil, int(loose.NacaNbrPoint), loose.finite_TE, loose.ThicknessSide, round(float(loose.Thickness), 2), round(float(loose.Chord), 1), len(loose.Coordinates), loose.State == ["Up-to-date"] or "Invalid" not in loose.State,
          round(loose.Shape.BoundBox.YMin, 2), round(loose.Shape.BoundBox.YMax, 2))
    # 2. a wrong file is refused with a message and the rib is left valid
    seen = []
    _o = _Qw3.QMessageBox.warning; _Qw3.QMessageBox.warning = staticmethod(lambda *a, **k: seen.append(a[-1]))
    ed.datRadio.setChecked(True); ed.datEdit.setText("/nonexistent/x.dat")
    bad = ed.applyNow(); still_valid = "Invalid" not in loose.State and loose.NacaProfil == "4412"
    _Qw3.QMessageBox.warning = _o
    # 3. the editor of a panel-generated rib: chord locked, default scope = panel; apply NACA 4412 to its panel
    ed2 = _RE.RibEditor(mid)
    banner = "belongs to" in ed2.banner.text() and not ed2.chordSpin.isEnabled() and ed2.scope() == "panel" and ed2.scopeButtons["wing"].isEnabled()
    ed2.nacaEdit.setText("4412"); ed2.applyNow(); d.recompute()
    p0 = [r.NacaProfil for r in panels[0].Ribs]; p1 = [r.NacaProfil for r in panels[1].Ribs]
    panel_scope = all(x == "4412" for x in p0) and p1[0] == "4412" and p1[1:] == ["2412", "2412"]     # the shared tip rib is in both panels
    # 4. the whole wing
    ed2.scopeButtons["wing"].setChecked(True); ed2.nacaEdit.setText("23012"); ed2.applyNow(); d.recompute()
    wing_scope = all(r.NacaProfil == "23012" for p in panels for r in p.Ribs) and wing.RootRib.NacaProfil == "23012"
    chords_kept = [round(float(r.Chord), 1) for r in panels[0].Ribs] == [250.0, 233.3, 216.7, 200.0]
    # 5. one undo step takes the whole wing back to the panel-scope state
    d.undo(); d.recompute()
    undone = [r.NacaProfil for r in panels[0].Ribs] == ["4412"] * 4 and panels[1].Ribs[1].NacaProfil == "2412"
    ed2.applyNow(); d.recompute()
    # 6. a rib created later by the panel copies the new profile (rebuild with one more intermediate rib)
    panels[0].IntermediateRibs = 3; d.recompute()
    new_ribs = all(r.NacaProfil == "23012" for r in panels[0].Ribs)
    inv_re = [o.Name for o in d.Objects if "Invalid" in o.State]
    FreeCAD.closeDocument(d.Name)
    ed.close(); ed2.close()
check("rib editor: opens on the rib's profile with a live read-out; a .dat rib becomes NACA (points, finite TE, centred thickness, chord applied); a wrong file is refused and the rib stays valid; a panel rib shows the banner and locks the chord; apply to the panel and to the whole wing (shared junction rib in both panels, chords untouched); a rib created later copies the profile",
      first == (False, True, 2.0, None, True, True, True)
      and ok1 and r1[:5] == ("4412", 30, True, "centered", 4.0) and r1[5] == 140.0 and r1[6] > 0 and r1[7] and r1[8] < 0 < r1[9]
      and not bad and len(seen) == 1 and still_valid and banner and panel_scope and wing_scope and chords_kept and undone and new_ribs and not inv_re,
      {"first": first, "applied": r1, "wrong file refused": (not bad, len(seen), still_valid), "banner/locked": banner, "panel scope": (p0, p1), "wing scope": wing_scope,
       "chords kept": chords_kept, "one undo step": undone, "new ribs copy the profile": new_ribs, "invalid": inv_re})

# 26b. the rib editor on the root rib of a wing whose first panel has a dihedral
with quiet():
    import airplanedesign.modules.airPlaneWing.wizardBuild as _WB5
    from airplanedesign.modules.airPlaneRib.ribEditor import RibEditor as _RE2
    d = FreeCAD.newDocument("rootrib")
    wing = _WB5.buildWing(d, [{"span": 300, "root_chord": 250, "tip_chord": 220, "dihedral": 30, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    d.recompute()
    ed = _RE2(wing.RootRib)
    enabled = {k: b.isEnabled() for k, b in ed.scopeButtons.items()}
    ed.thicknessSpin.setValue(2.0)
    ed.applyNow()
    from airplanedesign.modules.airPlaneStructure.spar import ribsOfWing as _rw
    all_thick = all(float(r.Thickness) == 2.0 for r in _rw(wing))
    ed.close()
    FreeCAD.closeDocument(d.Name)
check("rib editor on the root rib of a wing: 'The whole wing' is available and chosen, and Apply gives the thickness to every rib",
      enabled == {"rib": True, "panel": False, "wing": True} and all_thick, {"enabled": enabled, "all thick": all_thick})

# 27. the structure editor (phase 13.6)
with quiet():
    import airplanedesign.modules.airPlaneStructure.structureEditor as _SE
    import airplanedesign.modules.airPlaneStructure.structure as _ST
    import airplanedesign.modules.airPlaneWing.wizardBuild as _WB3
    d = FreeCAD.newDocument("structeditor")
    wing = _WB3.buildWing(d, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    d.recompute()
    _ST.addStructureProperty(wing)
    ed = _SE.StructureEditor(wing)
    empty = (ed.list.count(), len(ed.scene.items()) > 0)
    for key in ("strip", "tube", "key", "comb"):
        ed.buttons[key].click()
    d.recompute()
    kinds = sorted(type(o.Proxy).__name__ for o in _ST.elements(wing))
    drawn = len(ed.scene.items())
    texts = [ed.list.item(i).text() for i in range(ed.list.count())]
    ed.list.setCurrentRow(0); ed.buttons["combs"].click(); d.recompute()
    pair = sorted(type(o.Proxy).__name__ for o in _ST.elements(wing)).count("WingComb")
    ed.list.setCurrentRow(0); ed.buttons["front"].click(); ed.list.setCurrentRow(0); ed.buttons["rear"].click(); d.recompute()
    beside = sorted(round(float(o.ChordOffset), 3) for o in _ST.elements(wing) if type(o.Proxy).__name__ == "WingComb" and abs(float(o.ChordOffset)) > 1e-6)
    front_row = next(i for i in range(ed.list.count()) if ed.list.item(i).text().startswith("WingCombFront:"))
    ed.list.setCurrentRow(front_row)
    ed.form.widgets["BesideSpar"].setCurrentText("rear"); ed.form.widgets["BesideSpar"].activated.emit(2)
    fc = d.getObject("WingCombFront")
    to_rear = fc.BesideSpar == "rear" and fc.Proxy.offsetOf(fc) > 0
    comb_row = next(i for i in range(ed.list.count()) if ed.list.item(i).text().startswith("WingComb:"))
    ed.list.setCurrentRow(comb_row)
    shown = not ed.combBox.isHidden() and "SlotDepth" in ed.form.widgets and "SplitAt" in ed.form.widgets
    ed.form.widgets["SlotDepth"].setValue(4.0); ed.form.widgets["SlotDepth"].editingFinished.emit()
    depth_set = abs(float(d.getObject("WingComb").SlotDepth) - 4.0) < 1e-9
    ed.form.widgets["SplitAt"].setText("100, 200"); ed.form.widgets["SplitAt"].editingFinished.emit()
    cut_set = list(d.getObject("WingComb").SplitAt) == [100.0, 200.0]
    ed.form.widgets["Teeth"].setChecked(False)
    teeth_off = d.getObject("WingComb").Teeth is False
    ed.form.widgets["Side"].setCurrentText("bottom"); ed.form.widgets["Side"].activated.emit(1)
    side_set = d.getObject("WingComb").Side == "bottom"
    ed.list.setCurrentRow(0)
    spar_fields = sorted(ed.form.widgets)
    ed.form.widgets["Width"].setValue(9.0); ed.form.widgets["Width"].editingFinished.emit()
    spar_set = abs(float(d.getObject("WingSpar").Width) - 9.0) < 1e-9
    ed.form.widgets["ZMode"].setCurrentText("top"); ed.form.widgets["ZMode"].activated.emit(2)
    zmode_set = d.getObject("WingSpar").ZMode == "top"
    ed.form.widgets["Orientation"].setCurrentText("leading_edge"); ed.form.widgets["Orientation"].activated.emit(1)
    orient_set = d.getObject("WingSpar").Orientation == "leading_edge" and ed.form.widgets["Orientation"].count() == 3
    key_row = next(i for i in range(ed.list.count()) if ed.list.item(i).text().startswith("WingKey:"))
    ed.list.setCurrentRow(key_row)
    key_fields = sorted(ed.form.widgets)
    ed.form.widgets["Orientation"].setCurrentText("leading_edge"); ed.form.widgets["Orientation"].activated.emit(1)
    key_orient = d.getObject("WingKey").Orientation == "leading_edge" and "SlopeX" in key_fields
    ed.list.setCurrentRow(0)
    hidden = ed.combBox.isHidden()
    ed.removeButton.click()
    after = [type(o.Proxy).__name__ for o in _ST.elements(wing)]
    inv_s = [o.Name for o in d.Objects if "Invalid" in o.State]
    ed.close()
    FreeCAD.closeDocument(d.Name)
check("structure editor: add a strip spar, a tube spar, the wing key and a comb (one click each), the list describes them and the preview draws their cut-outs; Remove deletes the selected one",
      empty == (0, True) and kinds == ["WingComb", "WingKey", "WingSpar", "WingSpar"] and len(texts) == 4 and drawn > empty[0] + 8 and pair == 3 and len(beside) == 2 and beside[0] < 0 < beside[1] and to_rear and len(after) == 7 and shown and depth_set and cut_set and teeth_off and side_set and spar_set and zmode_set and orient_set and key_orient and "ZMode" in spar_fields and "Kind" in spar_fields and not hidden and not inv_s,
      {"empty": empty, "kinds": kinds, "items drawn": drawn, "combs after the pair": pair, "beside": beside, "texts": texts, "after remove": after, "invalid": inv_s})

# 28. the wing editor: profile, planform and ribs per panel (phase 14)
with quiet():
    import airplanedesign.modules.airPlaneWing.wingEditor as _WE
    import airplanedesign.modules.airPlaneStructure.spar as _SPm
    import airplanedesign.modules.airPlaneWing.wizardBuild as _WB4
    d = FreeCAD.newDocument("wingeditor")
    wing = _WB4.buildWing(d, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    d.recompute()
    ed = _WE.WingEditor(wing)
    tabs = [ed.tabs.tabText(i) for i in range(ed.tabs.count())]
    lazy = ed.structure is None
    ed.tabs.setCurrentIndex(3)
    sp = ed.structure
    sp.buttons["strip"].click()
    structure_ok = sp is not None and sp.list.count() == 1 and len(sp.wing.StructureElements) == 2
    before = len(_SPm.ribsOfWing(wing))
    ed.ribSpins[0].setValue(4)
    ed.profile.nacaEdit.setText("4412")
    bad = ed.profile.nacaEdit.text(); ed.profile.nacaEdit.setText("abc"); problem = ed.profile.error(); ed.profile.nacaEdit.setText(bad)
    ed.shapeCombo.setCurrentIndex(ed.shapeCombo.findData("elliptic"))
    ok_all = ed.applyNow()
    ribs = _SPm.ribsOfWing(wing)
    chords = [float(r.Chord) for r in ribs]
    naca = {r.NacaProfil for r in ribs}
    panel0 = int(wing.WingPanels[0].IntermediateRibs)
    inv = [o.Name for o in d.Objects if "Invalid" in o.State]
    reset_to_keep = ed.shapeCombo.currentData() == "keep"
    ed2 = _WE.WingEditor(wing)
    untouched = (not ed2.profileChanged()) and ed2.shape() == "keep" and not ed2.ribChanges() and ed2.ribSpins[0].value() == 4
    ed.close(); ed2.close()
    FreeCAD.closeDocument(d.Name)
check("wing editor: four tabs (Profile, Planform, Ribs, Structure: built when its tab is first shown, adds a spar at once); one Apply changes the ribs of a panel (2 -> 4), draws an elliptic planform (the tip chord falls under 10 % of the root chord) and gives every rib NACA 4412; a wrong code is reported; reopening shows the new state",
      tabs == ["Profile", "Planform", "Ribs", "Structure"] and lazy and structure_ok and ok_all and panel0 == 4 and len(ribs) == before + 2 and chords[-1] < 0.1 * chords[0]
      and naca == {"4412"} and problem and reset_to_keep and untouched and not inv,
      {"tabs": tabs, "lazy": lazy, "structure": structure_ok, "applied": ok_all, "ribs": (before, len(ribs)), "panel0": panel0, "chords": [round(c) for c in chords], "naca": naca, "problem": problem, "invalid": inv, "untouched": untouched})

# 29. the wizard remembers its settings and copies / pastes its table (phase 12.5)
with quiet():
    from PySide import QtWidgets as _Qw5
    import airplanedesign.modules.airPlaneWing.wizardDialog as _WD

    class _Store:
        def __init__(self, state=None):
            self.state = state
        def get(self):
            return self.state
        def set(self, state):
            self.state = state

    store = _Store()
    w1 = _WD.WizardDialog(store=store)
    first = len(w1.rows())
    clip = _Qw5.QApplication.clipboard()
    clip.setText("Span\tRoot chord\tTip chord\n500\t300\t200\n300,5\t\t100\n")
    w1.pasteTable()
    pasted = [(r["span"], r["root_chord"], r["tip_chord"]) for r in w1.rows()]
    w1.copyTable()
    copied = clip.text().splitlines()
    w1.nameEdit.setText("MyWing"); w1.profileEdit.setText("NACA 4412")
    w1.c0Spin.setValue(321.0); w1.shapeCombo.setCurrentIndex(w1.shapeCombo.findData("elliptic_te")); w1.panelsSpin.setValue(6)
    w1.tabs.setCurrentIndex(1)
    w1.accept()
    remembered = isinstance(store.state, dict) and store.state["name"] == "MyWing"
    w2 = _WD.WizardDialog(store=store)
    restored = (w2.nameEdit.text(), w2.profileEdit.text(), len(w2.rows()), w2.tabs.currentIndex(), w2.c0Spin.value(), w2.shapeCombo.currentData(), w2.panelsSpin.value())
    w3 = _WD.WizardDialog(store=_Store({"rows": "x", "tab": 9, "elliptic": {"shape": "nope", "c0": "a"}, "name": 5}))
    survived = len(w3.rows()) == 3
    w4 = _WD.WizardDialog(store=_Store({"rows": [{"span": "100", "tip_chord": "50"}]}))
    one_row = len(w4.rows()) == 1 and w4.rows()[0]["span"] == "100"
    for w in (w1, w2, w3, w4):
        w.close()
check("wizard: a new dialog starts from the example; Paste table reads a header and spreadsheet lines (decimal comma, empty cell, the root chord of the second panel chains to the tip of the first), Copy table puts tab separated text on the clipboard; Create remembers name, profile, table, elliptical tab and tab shown; the next dialog restores them; corrupt settings are ignored",
      first == 3 and pasted == [("500", "300", "200"), ("300.5", "200", "100")] and copied[0].startswith("Span\tRoot chord") and len(copied) == 3
      and remembered and restored == ("MyWing", "NACA 4412", 2, 1, 321.0, "elliptic_te", 6) and survived and one_row,
      {"first": first, "pasted": pasted, "copied": copied, "remembered": remembered, "restored": restored, "survived": survived, "one_row": one_row})

# 30. localisation: with the French catalog the dialogs are in French, the values stored in a document stay English (phase 15)
with quiet():
    from PySide import QtCore as _Qc4, QtWidgets as _Qw6
    import airplanedesign as _AP
    import airplanedesign.modules.airPlaneWing.wizardBuild as _WB6
    import airplanedesign.modules.airPlaneWing.wizardDialog as _WD2
    import airplanedesign.modules.airPlaneWing.wingEditor as _WE2
    import airplanedesign.modules.airPlaneRib.ribEditor as _RE3
    import airplanedesign.modules.airPlaneStructure.structure as _ST6
    d = FreeCAD.newDocument("french")
    wing = _WB6.buildWing(d, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}], profile="NACA 2412")
    d.recompute(); _ST6.addStructureProperty(wing)
    spar = _ST6.addSpar(wing, "strip", orientation="chord"); _ST6.addComb(wing, chord=60.0); d.recompute()
    qm = os.path.join(os.path.dirname(os.path.dirname(_AP.__file__)), "translations", "AirPlaneDesign_fr.qm")
    translator = _Qc4.QTranslator()
    loaded = translator.load(qm)
    nostore = type("NoStore", (), {"get": lambda self: None, "set": lambda self, state: None})()
    english = {}
    french = {}
    try:
        for label, install in (("en", False), ("fr", True)):
            if install:
                os.environ.pop("AIRPLANEDESIGN_SOURCE_LANG", None)  # now the catalog must be seen
                _Qc4.QCoreApplication.installTranslator(translator)
            out = english if label == "en" else french
            wz = _WD2.WizardDialog(store=nostore)
            out["wizard"] = (wz.tabs.tabText(0), wz.tabs.tabText(1), wz.buttonBox.button(_Qw6.QDialogButtonBox.Ok).text(), wz.table.horizontalHeaderItem(0).text(), wz.copyButton.text())
            wz.close()
            re_ = _RE3.RibEditor(wing.RootRib)
            out["rib"] = (re_.windowTitle().split(" - ")[0], re_.scopeButtons["wing"].text(), re_.xfoilButton.text())
            re_.close()
            we = _WE2.WingEditor(wing)
            we.tabs.setCurrentIndex(3)
            sp = we.structure
            sp.list.setCurrentRow(0)
            orient = sp.form.widgets["Orientation"]
            out["wing"] = ([we.tabs.tabText(i) for i in range(4)], sp.buttons["strip"].text(), sp.list.item(0).text()[:40],
                           sp.form.form.labelForField(orient).text(), [orient.itemText(i) for i in range(orient.count())], sp.buttons["strip"].toolTip())
            if label == "fr":
                orient.setCurrentIndex(orient.findText("bord d'attaque")); orient.activated.emit(orient.currentIndex())
                stored = d.getObject(spar.Name).Orientation
                data = orient.currentData()
            we.close()
    finally:
        _Qc4.QCoreApplication.removeTranslator(translator)
        os.environ["AIRPLANEDESIGN_SOURCE_LANG"] = "1"
    wz = _WD2.WizardDialog(store=nostore); back = wz.tabs.tabText(0); wz.close()
    FreeCAD.closeDocument(d.Name)
check("localisation: the French catalog loads; without it the dialogs are in English; with it the wizard, rib editor, wing editor and structure panel are in French (tabs, buttons, table header, list, field label, enumeration labels), a value picked in French is stored in English, and the English comes back when the catalog is removed",
      loaded and english["wizard"] == ("Wing", "Elliptical wing", "Create", "Span", "Copy table")
      and french["wizard"] == ("Aile", "Aile elliptique", "Créer", "Envergure", "Copier la table")
      and english["rib"] == ("Rib editor", "The whole wing", "XFoil...") and french["rib"] == ("Éditeur de nervure", "Toute l'aile", "XFoil...")
      and english["wing"][0] == ["Profile", "Planform", "Ribs", "Structure"] and french["wing"][0] == ["Profil", "Forme en plan", "Nervures", "Structure"]
      and french["wing"][1] == "Longeron plat" and french["wing"][5] == "Ajouter un longeron plat" and english["wing"][1] == "Strip spar" and english["wing"][5] == "Add a strip spar" and "(plat)" in french["wing"][2] and french["wing"][3] == "Orientation"
      and french["wing"][4] == ["perpendiculaire", "bord d'attaque", "corde"] and english["wing"][4] == ["perpendicular", "leading_edge", "chord"]
      and stored == "leading_edge" and data == "leading_edge" and back == "Wing",
      {"loaded": loaded, "en": english, "fr": french, "stored": stored, "back": back})

print("RESULT:", "PASS" if all(results) else "FAIL", "(%d checks)" % len(results))
