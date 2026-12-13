"""Write the fidelity compositions: small comps that each exercise one family of Fusion shape tools.

Each comp is rendered by Resolve (render_in_resolve.py) and the Resolve-saved comp and frames become test fixtures.
Run: uv run fidelity/make_comps.py
"""
from pathlib import Path

OUT = Path(__file__).parent / "comps"
SIZE = 512
END = 20


def spline(name, keys):
    """keys: [(frame, value)], eased in and out; a third item is a key flag ("StepIn", "StepOut"), which steps the
    segment ending at that key."""
    rows = []
    for i, (t, v, *flag) in enumerate(keys):
        parts = [f"{v}"]
        if i > 0:
            parts.append(f"LH = {{ {t - (t - keys[i - 1][0]) / 3:.4f}, {v} }}")
        if i < len(keys) - 1:
            parts.append(f"RH = {{ {t + (keys[i + 1][0] - t) / 3:.4f}, {v} }}")
        if flag:
            parts.append(f"Flags = {{ {flag[0]} = true }}")
        rows.append(f"[{t}] = {{ {', '.join(parts)} }},")
    return f"{name} = BezierSpline {{ KeyFrames = {{ {' '.join(rows)} }} }},"


def tool(name, kind, inputs, anim=None):
    rows = [f"[\"{k}\"] = Input {{ {v} }}," for k, v in inputs.items()]
    extra = []
    for k, keys in (anim or {}).items():
        rows.append(f'["{k}"] = Input {{ SourceOp = "{name}{k.replace(".", "")}", Source = "Value" }},')
        extra.append(spline(f"{name}{k.replace('.', '')}", keys))
    return [f"{name} = {kind} {{ Inputs = {{ {' '.join(rows)} }} }},"] + extra


def color(r, g, b):
    return {"Red": f"Value = {r}", "Green": f"Value = {g}", "Blue": f"Value = {b}"}


def comp(name, shapes):
    """shapes: list of (tool name, lines). Merged in order, rendered over a dark background."""
    lines = []
    for _, tl in shapes:
        lines += tl
    merge = {f"Input{i + 1}": f'SourceOp = "{n}", Source = "Output"' for i, (n, _) in enumerate(shapes)}
    lines += tool("All", "sMerge", merge)
    lines += tool("Render", "sRender", {"Width": f"Value = {SIZE}", "Height": f"Value = {SIZE}",
                                        "Input": 'SourceOp = "All", Source = "Output"'})
    lines += tool("Back", "Background", {"Width": f"Value = {SIZE}", "Height": f"Value = {SIZE}",
                                         "TopLeftRed": "Value = 0.08", "TopLeftGreen": "Value = 0.08",
                                         "TopLeftBlue": "Value = 0.1"})
    lines += tool("Over", "Merge", {"Background": 'SourceOp = "Back", Source = "Output"',
                                    "Foreground": 'SourceOp = "Render", Source = "Output"'})
    lines += tool("MediaOut1", "Saver", {"Index": 'Value = "0"', "Input": 'SourceOp = "Over", Source = "Output"'})
    text = (f"Composition {{\n\tCurrentTime = 0,\n\tRenderRange = {{ 0, {END} }},\n\tGlobalRange = {{ 0, {END} }},\n"
            "\tTools = {\n" + "".join(f"\t\t{line}\n" for line in lines) + "\t},\n}\n")
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.comp").write_text(text)


def at(x, y):
    return {"Translate.X": f"Value = {x}", "Translate.Y": f"Value = {y}"}


comp("rectangles", [
    ("Plain", tool("Plain", "sRectangle", {**at(-0.25, 0.2), "Width": "Value = 0.3", "Height": "Value = 0.15",
                                           **color(0.9, 0.35, 0.2)})),
    ("Rounded", tool("Rounded", "sRectangle", {**at(0.2, 0.2), "Width": "Value = 0.3", "Height": "Value = 0.2",
                                               "CornerRadius": "Value = 0.4", "Angle": "Value = 20",
                                               **color(0.2, 0.75, 0.7)})),
    ("Growing", tool("Growing", "sRectangle", {**at(0, -0.2), "Height": "Value = 0.1", **color(0.93, 0.9, 0.85)},
                     anim={"Width": [(0, 0.05), (20, 0.6)], "Angle": [(0, 0), (20, 45)]})),
])

comp("ellipses", [
    ("Circle", tool("Circle", "sEllipse", {**at(-0.25, 0.2), "Width": "Value = 0.2", "Height": "Value = 0.2",
                                           **color(0.9, 0.35, 0.2)})),
    ("Oval", tool("Oval", "sEllipse", {**at(0.2, 0.15), "Width": "Value = 0.35", "Height": "Value = 0.15",
                                       "Angle": "Value = 30", **color(0.2, 0.75, 0.7)})),
    ("Breathing", tool("Breathing", "sEllipse", {**at(0, -0.2), "Width": "Value = 0.3", **color(0.93, 0.9, 0.85)},
                       anim={"Height": [(0, 0.02), (10, 0.25), (20, 0.1)]})),
])

comp("polygons", [
    ("Pentagon", tool("Pentagon", "sNGon", {**at(-0.25, 0.2), "Sides": "Value = 5", "Width": "Value = 0.25",
                                            "Height": "Value = 0.25", **color(0.9, 0.35, 0.2)})),
    ("Hexagon", tool("Hexagon", "sNGon", {**at(0.2, 0.2), "Width": "Value = 0.35", "Height": "Value = 0.2",
                                          "Angle": "Value = 15", **color(0.2, 0.75, 0.7)})),
    ("Turning", tool("Turning", "sNGon", {**at(0, -0.2), "Sides": "Value = 3", "Width": "Value = 0.25",
                                          "Height": "Value = 0.25", **color(0.93, 0.9, 0.85)},
                     anim={"Angle": [(0, 0), (20, 120)]})),
])

comp("stars", [
    ("Five", tool("Five", "sStar", {**at(-0.25, 0.2), "Points": "Value = 5", "Width": "Value = 0.3",
                                    "Height": "Value = 0.3", **color(0.9, 0.35, 0.2)})),
    ("Spiky", tool("Spiky", "sStar", {**at(0.2, 0.2), "Points": "Value = 8", "Depth": "Value = 0.25",
                                      "Width": "Value = 0.35", "Height": "Value = 0.25", "Angle": "Value = 10",
                                      **color(0.2, 0.75, 0.7)})),
    ("Pulsing", tool("Pulsing", "sStar", {**at(0, -0.2), "Points": "Value = 4", "Width": "Value = 0.3",
                                          "Height": "Value = 0.3", **color(0.93, 0.9, 0.85)},
                     anim={"Depth": [(0, 0.1), (20, 0.8)]})),
])

open_path = ('Value = Polyline { Closed = false, Points = { { Linear = true, X = -0.15, Y = -0.05 }, '
             '{ Linear = true, X = 0, Y = 0.08 }, { Linear = true, X = 0.15, Y = -0.05 } } }')
comp("outlines", [
    ("Frame", tool("Frame", "sRectangle", {**at(-0.25, 0.2), "Width": "Value = 0.3", "Height": "Value = 0.2",
                                           "Solid": "Value = 0", "BorderWidth": "Value = 0.02",
                                           **color(0.9, 0.35, 0.2)})),
    ("Ring", tool("Ring", "sEllipse", {**at(0.2, 0.2), "Width": "Value = 0.25", "Height": "Value = 0.25",
                                       "Solid": "Value = 0", "BorderWidth": "Value = 0.01", **color(0.2, 0.75, 0.7)})),
    ("Bevel", tool("Bevel", "sPolygon", {"Center": "Value = { -0.25, -0.15 }", "Polyline": open_path,
                                         "Solid": "Value = 0", "BorderWidth": "Value = 0.025", "JoinStyle": "Value = 0",
                                         "CapStyle": "Value = 0", **color(0.93, 0.9, 0.85)})),
    ("Round", tool("Round", "sPolygon", {"Center": "Value = { 0.2, -0.15 }", "Polyline": open_path,
                                         "Solid": "Value = 0", "BorderWidth": "Value = 0.025", "JoinStyle": "Value = 2",
                                         "CapStyle": "Value = 2", **color(0.93, 0.9, 0.85)})),
    ("Thick", tool("Thick", "sPolygon", {"Center": "Value = { 0, -0.32 }", "Polyline": open_path,
                                         "Solid": "Value = 0", "JoinStyle": "Value = 1", "CapStyle": "Value = 1",
                                         **color(0.9, 0.35, 0.2)},
                   anim={"BorderWidth": [(0, 0.005), (20, 0.04)]})),
])

comp("write-on", [
    ("Drawing", tool("Drawing", "sEllipse", {**at(-0.2, 0.15), "Width": "Value = 0.3", "Height": "Value = 0.3",
                                             "Solid": "Value = 0", "BorderWidth": "Value = 0.02",
                                             **color(0.9, 0.35, 0.2)},
                     anim={"WriteLength": [(0, 0), (20, 1)]})),
    ("Sliding", tool("Sliding", "sRectangle", {**at(0.2, 0.15), "Width": "Value = 0.3", "Height": "Value = 0.3",
                                               "Solid": "Value = 0", "BorderWidth": "Value = 0.02",
                                               "WriteLength": "Value = 0.3", **color(0.2, 0.75, 0.7)},
                     anim={"WritePosition": [(0, 0), (20, 1)]})),
    ("Line", tool("Line", "sPolygon", {"Center": "Value = { 0, -0.2 }", "Polyline": open_path,
                                       "Solid": "Value = 0", "BorderWidth": "Value = 0.02",
                                       **color(0.93, 0.9, 0.85)},
                  anim={"WriteLength": [(0, 0), (20, 1)]})),
])

comp("sampled", [
    ("Orbit", tool("Orbit", "sEllipse", {"Width": "Value = 0.12", "Height": "Value = 0.12", **color(0.9, 0.35, 0.2),
                                         "Translate.X": 'Value = 0, Expression = "0.25 * cos(time / 4)"',
                                         "Translate.Y": 'Value = 0, Expression = "0.25 * sin(time / 4)"'})),
    ("Wobble", tool("Wobble", "sRectangle", {"Width": "Value = 0.3", "Height": "Value = 0.06",
                                             **color(0.2, 0.75, 0.7), "Angle": 'SourceOp = "WobbleAngle", Source = "X"'})),
    ("Pulse", tool("Pulse", "sPolygon", {"Center": 'Value = { 0, -0.3 }, Expression = "Point(0.1 * sin(time / 3), -0.3)"',
                                         "Size": 'Value = 1, Expression = "0.6 + 0.4 * sin(time / 2)"',
                                         "Polyline": open_path, "Solid": "Value = 0", "BorderWidth": "Value = 0.02",
                                         **color(0.93, 0.9, 0.85)})),
])
# A Shake modifier (Fusion's random wobble) drives the rectangle's angle.
(OUT / "sampled.comp").write_text((OUT / "sampled.comp").read_text().replace(
    "\tTools = {\n", '\tTools = {\n\t\tWobbleAngle = Shake { Inputs = { RandomSeed = Input { Value = 7 }, '
    'Smoothness = Input { Value = 4 }, XMinimum = Input { Value = -30 }, XMaximum = Input { Value = 30 } } },\n', 1))

# Stepped keys: the kept frames (0, 5, 10, 15, 20) fall inside the stepped segments, not on their keys.
comp("stepped", [
    ("Hop", tool("Hop", "sRectangle", {"Width": "Value = 0.1", "Height": "Value = 0.1", **color(0.9, 0.35, 0.2)},
                 anim={"Translate.X": [(0, -0.3), (3, -0.1, "StepIn"), (8, 0.1, "StepIn"), (13, 0.3, "StepIn"),
                                       (18, 0, "StepIn")],
                       "Translate.Y": [(0, 0.32), (3, 0.38, "StepIn"), (8, 0.32, "StepIn"), (13, 0.38, "StepIn"),
                                       (18, 0.32, "StepIn")]})),
    ("Grow", tool("Grow", "sRectangle", {**at(-0.25, 0.08), "Height": "Value = 0.1", **color(0.2, 0.75, 0.7)},
                  anim={"Width": [(0, 0.05), (4, 0.15, "StepIn"), (9, 0.25, "StepIn"), (14, 0.35, "StepIn")]})),
    ("Snap", tool("Snap", "sEllipse", {**at(0.25, 0.08), "Width": "Value = 0.2", **color(0.93, 0.9, 0.85)},
                  anim={"Height": [(0, 0.05), (8, 0.2, "StepOut"), (16, 0.1, "StepOut")]})),
    # Eased, then held, then eased again, in one spline.
    ("Turn", tool("Turn", "sRectangle", {**at(-0.25, -0.25), "Width": "Value = 0.3", "Height": "Value = 0.06",
                                         **color(0.93, 0.9, 0.85)},
                  anim={"Angle": [(0, 0), (8, 40), (14, 90, "StepIn"), (20, 130)]})),
    ("Light", tool("Light", "sEllipse", {**at(0.25, -0.25), "Width": "Value = 0.2", "Height": "Value = 0.2"},
                   anim={"Red": [(0, 0.9), (7, 0.2, "StepIn"), (12, 0.93, "StepIn")],
                         "Green": [(0, 0.35), (7, 0.75, "StepIn"), (12, 0.9, "StepIn")],
                         "Blue": [(0, 0.2), (7, 0.7, "StepIn"), (12, 0.85, "StepIn")],
                         "Opacity": [(0, 1), (17, 0.4, "StepOut")]})),
])

print("wrote", ", ".join(sorted(p.stem for p in OUT.glob("*.comp"))))
