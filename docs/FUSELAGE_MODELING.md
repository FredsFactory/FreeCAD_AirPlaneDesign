# How the fuselage is modelled

This document tells how the workbench builds the envelope of a fuselage, and why. [Version française](FUSELAGE_MODELING.fr.md).

## 1. What you describe: stations

A fuselage is a series of **stations** from the nose to the tail. Each gives:

| Value | Meaning |
|---|---|
| `x` | position from the nose along the axis (mm) |
| `width`, `height` | size of the section (mm); 0 and 0 make a point, at the nose or the tail |
| `z` | height of the centre of the section (mm) |
| `shape` | `round`, `ellipse`, `rectangle` (round corners, `corner_radius`) or `outline` (`.dat` outline) |

A **segment** goes from one station to the next. The shape is symmetric left to right. The frame of the fuselage has its origin at the nose, X towards
the tail, Y spanwise, Z up.

## 2. From a station to a section

Each station becomes a closed outline in a plane across the axis. All outlines turn the same way and start on the right side, so that the envelope does
not twist. The ellipse and the free outline are one periodic curve; the rounded rectangle is made of lines and arcs, replaced by one curve when the
fuselage mixes sections that do not have as many edges.

## 3. The smooth shape: curves, then bands

### 3.1 The curves

Width, height, height of the centre and corner radius each follow a curve of `x`: one cubic per segment (monotone Hermite interpolation, the method of
Fritsch and Carlson). The curve:

- goes **exactly** through every station;
- **never goes past** them: between two stations each value stays between theirs, even when they are close;
- is flat where the value turns (the widest place, for instance);
- keeps its slope from one segment to the next.

The slope at an inner station is the weighted harmonic mean of the slopes of the two segments around it (0 when they have opposite signs); at both ends
it comes from the first two segments, limited so as not to overshoot. Code: `betweenStations` and `tangents` in `airplanedesign/core/fuselage.py`.

### 3.2 The sections in between

Each segment is cut in **4**; the three sections added take their sizes on the curves. When the two stations of a segment do not have the same kind of
section (an ellipse then a rectangle), both outlines are drawn at the size wanted and each point of the section in between is taken between the two,
according to where it is: one shape turns into the other.

### 3.3 The bands

The sections are joined by **straight lines** (a ruled surface) and closed into one solid. With 4 bands per segment the difference with a curved
surface is very small.

## 4. Why not one curved surface

The previous version stretched **one spline surface** from the nose to the tail. Sections cut in it were right, but the booleans of OpenCascade failed
on it **without saying so**: on an aircraft of 14 stations the seat of the wing was not cut, that of the fin hardly at all, only half the face of the
fuselage was drawn, and the shape was still called valid. Other smoothing degrees, resampled sections and a single surface of degree 1 failed too.
Straight bands are cut correctly.

The spline surface also overshot between close stations (126 mm wide instead of about 108 near the nose of that aircraft).

## 5. What is made from the envelope

1. **Propeller spinner**: the front, over `SpinnerLength`, is taken off and becomes an object of its own with a rounded nose.
2. **Seats**: the room of the wing, the stabiliser and the fin (their root profile, extended) is taken out.
3. **Formers and stringers**: taken from the whole envelope cut at their place, then lightened, notched and fitted to the seats.

Length, volume and wetted area are those of the whole fuselage, without seats or spinner.

## 6. The check of the seats

As OpenCascade can fail in silence, every seat cut is checked:

- every face of the result must be **drawn in full** (at least 90 % of its area);
- **probe points**, taken both in the fuselage (from the stations) and in the seat, must no longer be in the material (a test on the mesh, three rays).

On failure the change is **refused** with the name of the surface: move a station, or tick *Straight lines between the stations*. The check works by
samples: it finds a cut that did not happen, it does not prove every detail. It covers the envelope, not the formers or stringers.

## 7. Choosing the shape

| Setting | Shape | Use |
|---|---|---|
| *Straight lines between the stations* off (default) | the curves of § 3, in bands | smooth look |
| on (`Ruled`) | straight from station to station | a faceted build, or when a cut is refused |

To act on the shape, **add or move stations** where the outline changes direction.

## 8. Limits

- The bands show an edge at every section: **light grey** for the computed sections, dark for your stations and the cuts.
- The volume shown is computed on the mesh: that of OpenCascade can be several percent off when the fuselage mixes kinds of section.
- The shape is smooth to the eye, not continuous in curvature: it is not a fairing surface for a precision mould.
- A smooth fuselage saved before this change takes the new shape at its next recompute; it goes through the same stations.

## For developers

The code is in `airplanedesign/modules/airPlaneFuselage/fuselageObject.py`: `smoothSections`, `buildShape`, `seatFault`. `SECTIONS_PER_BAY` (4) and
`SMOOTH_BY_SECTIONS` are internal; `SMOOTH_BY_SECTIONS = False` gives the old spline surface, usable only without seats (the check of § 6 then refuses
the cuts that fail).
