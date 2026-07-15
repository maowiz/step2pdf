"""TechDraw page creation, projection views, rule-based dimensions, PDF export.

Must run inside the GUI-capable FreeCAD executable (exportPageAsPdf needs the
Qt graphics scene).  Launch:  freecad.exe main.py
"""
import os
import time
import FreeCAD as App

STD_SCALES = [1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 500, 1000]  # ISO 5455 1:N
STD_SCALES_UP = [2, 5, 10]                                        # N:1 enlargement
GAP = 18.0                    # gap between views (paper mm)
# usable cluster region on A4 landscape: x 15..245 (title block right of 148
# only affects the bottom), y 60..182 (headroom above for the width dim)
REGION_X, REGION_W = 15.0, 230.0
REGION_Y, REGION_H = 60.0, 122.0


def _scale_label(n):
    return "1:%g" % n


def pick_scale(bb):
    """Pick a standard scale so the first-angle 3-view cluster fits the region."""
    need_w = max(bb.XLength + bb.YLength, 1.0)     # front + right widths
    need_h = max(bb.ZLength + bb.YLength, 1.0)     # front + top heights
    fit = min((REGION_W - GAP) / need_w, (REGION_H - GAP) / need_h)
    if fit >= 1.0:
        best = 1.0
        for n in STD_SCALES_UP:
            if n <= fit:
                best = float(n)
        return best, ("1:1" if best == 1.0 else "%d:1" % int(best))
    for n in STD_SCALES:                           # smallest reduction that fits
        if 1.0 / n <= fit:
            return 1.0 / n, _scale_label(n)
    return 1.0 / 1000, "1:1000"


def find_template():
    base = os.path.join(App.getResourceDir(), "Mod", "TechDraw", "Templates")
    # FreeCAD 1.1+: real templates live in ISO/ subfolder (frame + title block)
    for rel in (os.path.join("ISO", "A4_Landscape_TD.svg"),
                os.path.join("ISO", "A4_Landscape_ISO5457_minimal.svg"),
                "A4_LandscapeTD.svg"):
        p = os.path.join(base, rel)
        if os.path.exists(p):
            return p
    raise RuntimeError("No A4 landscape TechDraw template found in " + base)


def make_page(doc, part_name, scale_label):
    page = doc.addObject("TechDraw::DrawPage", "Page")
    tpl = doc.addObject("TechDraw::DrawSVGTemplate", "Template")
    tpl.Template = find_template()
    page.Template = tpl
    page.KeepUpdated = True     # render even when page not open in a window

    # fill title block: exact keys for the ISO A4_Landscape_TD template,
    # loose keyword fallback for any other template; never fail on a miss
    fields = dict(tpl.EditableTexts)
    exact = {
        "FC-Title": part_name,
        "Drawing_number": part_name.upper(),
        "FC-Date": time.strftime("%Y-%m-%d"),
        "FC-SC": scale_label,
        "FC-SH": "1 / 1",
        "Designed_by_Name": "STEP2PDF (auto)",
        "copyright": "generated drawing - STEP2PDF pipeline",
        "Subtitle": "auto-generated from STEP model",
        "title": part_name,
        "drawing_number": part_name.upper(),
        "date_of_issue": time.strftime("%Y-%m-%d"),
        "creator": "STEP2PDF (auto)",
        "sheet_number": "1/1",
    }
    loose = {"title": part_name, "date": time.strftime("%Y-%m-%d"),
             "scale": scale_label, "sheet": "1 / 1"}
    for key in fields:
        if key in exact:
            fields[key] = exact[key]
            continue
        k = key.lower()
        for pat, val in loose.items():
            if pat in k:
                fields[key] = val
                break
    tpl.EditableTexts = fields
    return page


def add_projections(doc, page, source_obj, scale, bb):
    group = doc.addObject("TechDraw::DrawProjGroup", "Projections")
    page.addView(group)
    group.Source = [source_obj]
    group.ProjectionType = "First angle"        # German client => ISO first angle
    group.ScaleType = "Custom"
    group.Scale = scale
    group.addProjection("Front")
    group.addProjection("Top")
    group.addProjection("Right")

    # manual first-angle layout from the model bounding box (paper mm):
    # right view sits LEFT of front, top view sits BELOW front
    g = GAP
    fw, fh = bb.XLength * scale, bb.ZLength * scale     # front view w/h
    dw = bb.YLength * scale                             # depth (right w / top h)
    try:
        group.AutoDistribute = False
        for item in group.Views:
            t = getattr(item, "Type", "")
            if t == "Right":
                item.X, item.Y = -(fw / 2 + g + dw / 2), 0.0
            elif t == "Top":
                item.X, item.Y = 0.0, -(fh / 2 + g + dw / 2)
    except Exception as e:
        App.Console.PrintWarning("manual layout failed, keeping auto: %s\n" % e)
        group.AutoDistribute = True

    # centre the whole cluster in the usable region
    cluster_w, cluster_h = dw + g + fw, dw + g + fh
    left = REGION_X + max(0.0, (REGION_W - cluster_w) / 2)
    bottom = REGION_Y + max(0.0, (REGION_H - cluster_h) / 2)
    group.X = left + dw + g + fw / 2
    group.Y = bottom + dw + g + fh / 2
    doc.recompute()
    return group


def wait_for_render(page, timeout=30.0):
    """TechDraw hidden-line rendering is asynchronous: poll until every
    part view has visible geometry (or timeout)."""
    try:
        import FreeCADGui
        from PySide import QtGui
    except ImportError:
        time.sleep(3)
        return True

    views = []
    for v in page.Views:
        if v.isDerivedFrom("TechDraw::DrawViewCollection"):
            views += [c for c in v.Views if c.isDerivedFrom("TechDraw::DrawViewPart")]
        elif v.isDerivedFrom("TechDraw::DrawViewPart"):
            views.append(v)
    t0 = time.time()
    probe_err = [None]
    while time.time() - t0 < timeout:
        QtGui.QApplication.processEvents()
        done = 0
        for v in views:
            try:                          # probe: any projected vertex yet?
                if v.getVertexByIndex(0) is not None:
                    done += 1
            except Exception as e:
                if probe_err[0] is None:
                    probe_err[0] = "%s: %s" % (type(e).__name__, e)
                    App.Console.PrintWarning("render probe: %s\n" % probe_err[0])
        if views and done == len(views):
            # one extra event-loop settle for the QGraphicsScene
            for _ in range(10):
                QtGui.QApplication.processEvents()
                time.sleep(0.05)
            return True
        time.sleep(0.25)
    return False


def _view_items(view, getter, kind):
    """Collect (index, item) via getVertexByIndex/getEdgeByIndex until exhausted."""
    out = []
    for i in range(0, 500):
        try:
            item = getter(i)
        except Exception:
            break
        if item is None:
            break
        out.append((i, item))
    return out


def add_bbox_dimensions(doc, page, view, bb, scale, skip_values=()):
    """Overall width (X) and height (Y) dims on the front view, via extreme vertices.

    skip_values: dimension values already covered by a diameter dim (a tube
    gets length + OD, not a redundant width equal to the OD)."""
    added = []
    verts = _view_items(view, view.getVertexByIndex, "vertex")
    if len(verts) < 2:
        return added

    def covered(value):
        return any(abs(value - s) < 0.01 for s in skip_values)
    pts = [(i, v.Point.x, v.Point.y) for i, v in verts]
    ix_min = min(pts, key=lambda p: p[1])
    ix_max = max(pts, key=lambda p: p[1])
    iy_min = min(pts, key=lambda p: p[2])
    iy_max = max(pts, key=lambda p: p[2])

    # vertex coords are unscaled model units (ProjGroupItem.Scale lies: the
    # group owns the real scale) -> use the passed-in page scale for paper mm
    vs = scale
    span_y = (max(p[2] for p in pts) - min(p[2] for p in pts)) * vs
    span_x = (max(p[1] for p in pts) - min(p[1] for p in pts)) * vs

    if ix_min[0] != ix_max[0] and not covered(span_x / vs):
        try:
            dim = doc.addObject("TechDraw::DrawViewDimension", "DimWidth")
            dim.Type = "DistanceX"
            dim.References2D = [(view, "Vertex%d" % ix_min[0]),
                                (view, "Vertex%d" % ix_max[0])]
            page.addView(dim)
            dim.Y = span_y / 2 + 12          # above the view: always clear space
            added.append("overall_x")
        except Exception as e:
            App.Console.PrintWarning("width dim failed: %s\n" % e)
    if iy_min[0] != iy_max[0] and not covered(span_y / vs):
        try:
            dim = doc.addObject("TechDraw::DrawViewDimension", "DimHeight")
            dim.Type = "DistanceY"
            dim.References2D = [(view, "Vertex%d" % iy_min[0]),
                                (view, "Vertex%d" % iy_max[0])]
            page.addView(dim)
            dim.X = span_x / 2 + 12
            added.append("overall_y")
        except Exception as e:
            App.Console.PrintWarning("height dim failed: %s\n" % e)
    return added


def add_diameter_dimensions(doc, page, view, cylinders, scale, max_dims=2):
    """Diameter dims for circular edges in a view that match known 3D cylinder radii."""
    added = []
    known_r = sorted({c["radius"] for c in cylinders}, reverse=True)
    if not known_r:
        return added
    edges = _view_items(view, view.getEdgeByIndex, "edge")
    used_r = set()
    for i, e in edges:
        if len(added) >= max_dims:
            break
        try:
            curve = e.Curve
            if curve.TypeId not in ("Part::GeomCircle",):
                continue
            r3d = curve.Radius            # edge geometry is in model units
            match = next((kr for kr in known_r
                          if abs(kr - r3d) < max(0.02 * kr, 0.05) and kr not in used_r),
                         None)
            if match is None:
                continue
            dim = doc.addObject("TechDraw::DrawViewDimension", "DimDia%d" % i)
            dim.Type = "Diameter"
            dim.References2D = [(view, "Edge%d" % i)]
            page.addView(dim)
            k = len(added)                # spread stacked labels apart
            dim.X = (curve.Center.x + match) * scale + 12 + k * 26
            dim.Y = (curve.Center.y + match) * scale + 8 + k * 18
            used_r.add(match)
            added.append("dia_%.1f" % (2 * match))
        except Exception as ex:
            App.Console.PrintWarning("dia dim on edge %d failed: %s\n" % (i, ex))
    return added


def export_pdf(page, pdf_path):
    import TechDrawGui
    try:
        # open the page in an MDI window so template + views enter the
        # QGraphicsScene; without this the exported PDF misses content
        import FreeCADGui as Gui
        page.ViewObject.doubleClicked()
        Gui.updateGui()
        from PySide import QtGui
        for _ in range(20):
            QtGui.QApplication.processEvents()
            time.sleep(0.05)
    except Exception as e:
        App.Console.PrintWarning("page open before export failed: %s\n" % e)
    TechDrawGui.exportPageAsPdf(page, pdf_path)
    return os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 1000
