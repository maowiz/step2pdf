"""Generate synthetic pipe-family STEP samples with FreeCAD's Part API.

Run headless:  FreeCADCmd.exe make_samples.py
Creates: straight pipe, 90-degree elbow, tee, flange  -> ../input_steps/
All parts are self-generated => zero license issues for the proposal.
Dimensions loosely follow DN50 (2") pipe proportions, in mm.
"""
import os
import FreeCAD as App
import Part
from FreeCAD import Vector

OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "input_steps"))
os.makedirs(OUT, exist_ok=True)

OD = 60.3     # outer diameter (DN50)
WALL = 3.9    # wall thickness
ID = OD - 2 * WALL


def export(shape, name):
    path = os.path.join(OUT, name + ".step")
    shape.exportStep(path)
    print("  wrote", path)


def straight_pipe(length=200.0):
    outer = Part.makeCylinder(OD / 2, length)
    inner = Part.makeCylinder(ID / 2, length)
    return outer.cut(inner)


def elbow_90(bend_radius=76.0):
    # quarter torus (90-degree bend), hollow
    outer = Part.makeTorus(bend_radius, OD / 2, Vector(0, 0, 0), Vector(0, 0, 1), 0, 360, 90)
    inner = Part.makeTorus(bend_radius, ID / 2, Vector(0, 0, 0), Vector(0, 0, 1), 0, 360, 90)
    return outer.cut(inner)


def tee(run_len=200.0, branch_len=100.0):
    run_o = Part.makeCylinder(OD / 2, run_len, Vector(-run_len / 2, 0, 0), Vector(1, 0, 0))
    br_o = Part.makeCylinder(OD / 2, branch_len, Vector(0, 0, 0), Vector(0, 0, 1))
    solid = run_o.fuse(br_o)
    run_i = Part.makeCylinder(ID / 2, run_len, Vector(-run_len / 2, 0, 0), Vector(1, 0, 0))
    br_i = Part.makeCylinder(ID / 2, branch_len, Vector(0, 0, 0), Vector(0, 0, 1))
    return solid.cut(run_i.fuse(br_i))


def flange(od=165.0, thick=18.0, bore=ID, bcd=125.0, holes=4, hole_d=18.0, neck_h=30.0):
    body = Part.makeCylinder(od / 2, thick)
    neck = Part.makeCylinder(OD / 2 + WALL, neck_h, Vector(0, 0, thick))
    solid = body.fuse(neck)
    solid = solid.cut(Part.makeCylinder(bore / 2, thick + neck_h))
    import math
    for i in range(holes):
        a = 2 * math.pi * i / holes
        c = Vector(bcd / 2 * math.cos(a), bcd / 2 * math.sin(a), 0)
        solid = solid.cut(Part.makeCylinder(hole_d / 2, thick, c))
    return solid


print("Generating synthetic samples ->", OUT)
export(straight_pipe(), "pipe_straight_dn50")
export(elbow_90(), "pipe_elbow90_dn50")
export(tee(), "pipe_tee_dn50")
export(flange(), "pipe_flange_dn50")
print("Done.")
