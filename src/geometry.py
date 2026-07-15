"""3D geometry analysis: bounding box, cylindrical-face detection, family classifier.

Pure Part-API code - runs identically in GUI and headless mode.
"""
import math


def bounding_box(shape):
    bb = shape.BoundBox
    return {"x": bb.XLength, "y": bb.YLength, "z": bb.ZLength,
            "diag": bb.DiagonalLength}


def find_cylinders(shape):
    """Return deduplicated list of cylindrical features: radius + axis direction."""
    cyls = []
    for face in shape.Faces:
        surf = face.Surface
        if surf.TypeId != "Part::GeomCylinder":
            continue
        axis = surf.Axis
        axis = (round(abs(axis.x), 3), round(abs(axis.y), 3), round(abs(axis.z), 3))
        cyls.append({"radius": round(surf.Radius, 3), "axis": axis})
    # dedupe by (radius, axis)
    seen, out = set(), []
    for c in cyls:
        key = (c["radius"], c["axis"])
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def find_torus(shape):
    for face in shape.Faces:
        if face.Surface.TypeId == "Part::GeomToroid":
            return {"major": round(face.Surface.MajorRadius, 3),
                    "minor": round(face.Surface.MinorRadius, 3)}
    return None


def classify(shape):
    """Classify into: straight_pipe | elbow | tee | flange | unknown.

    Conservative rules; anything ambiguous -> unknown (projection-only sheet).
    """
    cyls = find_cylinders(shape)
    torus = find_torus(shape)
    bb = bounding_box(shape)

    if torus:
        return "elbow"

    if not cyls:
        return "unknown"

    axes = {c["axis"] for c in cyls}
    radii = sorted({c["radius"] for c in cyls})

    if len(axes) == 1:
        # all cylinders share one axis direction
        dims = sorted([bb["x"], bb["y"], bb["z"]])
        # flange: flat disc (length much smaller than diameter) or many small holes
        small_holes = [r for r in radii if r < radii[-1] * 0.35]
        if len(cyls) >= 3 and small_holes:
            return "flange"
        if dims[2] > 1.5 * dims[1]:  # clearly elongated
            return "straight_pipe"
        return "flange" if dims[2] < dims[1] * 0.8 else "straight_pipe"

    if len(axes) == 2:
        return "tee"

    return "unknown"


def analysis_report(shape):
    return {"bbox": bounding_box(shape),
            "cylinders": find_cylinders(shape),
            "torus": find_torus(shape),
            "family": classify(shape)}
