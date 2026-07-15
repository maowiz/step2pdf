"""STEP -> 2D drawing PDF batch pipeline (MVP).

Launch inside GUI-capable FreeCAD (PDF export needs the Qt graphics scene):

    "C:\\Program Files\\FreeCAD 1.0\\bin\\freecad.exe" main.py

Scans ../input_steps/*.step|*.stp, writes ../output_drawings/<name>_drawing.pdf
plus a structured JSON log per run in ../logs/.
"""
import os
import sys
import json
import time
import traceback

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import FreeCAD as App
import Part
import geometry
import drawing

IN_DIR = os.path.join(ROOT, "input_steps")
OUT_DIR = os.path.join(ROOT, "output_drawings")
LOG_DIR = os.path.join(ROOT, "logs")
for d in (OUT_DIR, LOG_DIR):
    os.makedirs(d, exist_ok=True)


def dims_has_dia(dims):
    return any(d.startswith("dia_") for d in dims)


def process_one(step_path):
    name = os.path.splitext(os.path.basename(step_path))[0]
    rec = {"file": os.path.basename(step_path), "status": "ok", "family": None,
           "scale": None, "dimensions": [], "error": None}
    doc = App.newDocument("work_" + name)
    try:
        # ---- import: read all solids, compound if multiple --------------------
        shape = Part.Shape()
        shape.read(step_path)
        if shape.isNull() or not shape.Solids:
            rec["status"] = "import_failed"
            rec["error"] = "no solid geometry found"
            return rec
        solids = shape.Solids
        merged = solids[0] if len(solids) == 1 else Part.makeCompound(solids)

        # orient the part so its longest axis lies horizontal on the sheet
        b = merged.BoundBox
        origin = App.Vector(0, 0, 0)
        if b.ZLength >= b.XLength and b.ZLength >= b.YLength:
            merged.rotate(origin, App.Vector(0, 1, 0), 90)      # Z -> X
        elif b.YLength > b.XLength:
            merged.rotate(origin, App.Vector(0, 0, 1), 90)      # Y -> X

        # centre the bounding box on the origin so view anchors == view centres
        # (otherwise asymmetric parts shift views and dimensions off layout)
        b = merged.BoundBox
        merged.translate(App.Vector(-(b.XMin + b.XMax) / 2,
                                    -(b.YMin + b.YMax) / 2,
                                    -(b.ZMin + b.ZMax) / 2))

        obj = doc.addObject("Part::Feature", "Model")
        obj.Shape = merged
        doc.recompute()

        # ---- analyze ----------------------------------------------------------
        info = geometry.analysis_report(merged)
        rec["family"] = info["family"]
        bb = merged.BoundBox
        scale, scale_label = drawing.pick_scale(bb)
        rec["scale"] = scale_label

        # ---- page + views -----------------------------------------------------
        page = drawing.make_page(doc, name, scale_label)
        group = drawing.add_projections(doc, page, obj, scale, bb)
        if not drawing.wait_for_render(page):
            rec["status"] = "render_timeout"

        # ---- rule-based dimensions (never fatal) ------------------------------
        try:
            front = group.getItemByLabel("Front") if hasattr(group, "getItemByLabel") else None
            if front is None:
                front = group.Anchor  # anchor of a ProjGroup is the Front view
            dims = []
            dims += drawing.add_diameter_dimensions(doc, page, front,
                                                    info["cylinders"], scale)
            # circles are often only visible in the other views: try them all
            for v in group.Views:
                if v is not front and not dims_has_dia(dims):
                    dims += drawing.add_diameter_dimensions(doc, page, v,
                                                            info["cylinders"], scale,
                                                            max_dims=2)
            # overall dims, skipping any direction already covered by a diameter
            dia_vals = {float(d.split("_")[1]) for d in dims if d.startswith("dia_")}
            dims += drawing.add_bbox_dimensions(doc, page, front, bb, scale,
                                                skip_values=dia_vals)
            doc.recompute()
            drawing.wait_for_render(page, timeout=10)
            rec["dimensions"] = dims
            if not dims and rec["status"] == "ok":
                rec["status"] = "projection_only"
        except Exception:
            App.Console.PrintWarning(traceback.format_exc())
            if rec["status"] == "ok":
                rec["status"] = "projection_only"

        # ---- export -----------------------------------------------------------
        pdf_path = os.path.join(OUT_DIR, name + "_drawing.pdf")
        if not drawing.export_pdf(page, pdf_path):
            rec["status"] = "export_failed"
            rec["error"] = "pdf missing or too small"
        rec["pdf"] = pdf_path
        # keep the FCStd around for screenshots/debugging
        doc.saveAs(os.path.join(OUT_DIR, name + ".FCStd"))
    except Exception as e:
        rec["status"] = "error"
        rec["error"] = "%s: %s" % (type(e).__name__, e)
        App.Console.PrintError(traceback.format_exc())
    finally:
        try:
            App.closeDocument(doc.Name)
        except Exception:
            pass
    return rec


def run():
    files = sorted(f for f in os.listdir(IN_DIR)
                   if f.lower().endswith((".step", ".stp")))
    print("=" * 60)
    print("STEP2PDF batch run  —  %d file(s)" % len(files))
    print("=" * 60)
    results = []
    t0 = time.time()
    for f in files:
        print("-> processing", f)
        rec = process_one(os.path.join(IN_DIR, f))
        print("   %s  family=%s scale=%s dims=%s" %
              (rec["status"].upper(), rec["family"], rec["scale"],
               ",".join(rec["dimensions"]) or "-"))
        results.append(rec)
    summary = {
        "when": time.strftime("%Y-%m-%d %H:%M:%S"),
        "files": len(files),
        "ok": sum(1 for r in results if r["status"] in ("ok", "projection_only")),
        "elapsed_s": round(time.time() - t0, 1),
        "results": results,
    }
    log_path = os.path.join(LOG_DIR, "run_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    with open(log_path, "w") as fh:
        json.dump(summary, fh, indent=2)
    print("=" * 60)
    print("done: %d/%d ok  (%.1fs)  log: %s" %
          (summary["ok"], len(files), summary["elapsed_s"], log_path))
    return summary


run()
# when driven by freecad.exe, close the GUI when finished
if "--keep-open" not in sys.argv:
    try:
        import FreeCADGui
        FreeCADGui.getMainWindow().close()
    except Exception:
        pass
    os._exit(0)
