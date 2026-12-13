from pathlib import Path

import pytest

from fusion2lottie import ConversionError, check, convert, needs_samples, parse
from lottie_eval import find, transform_of, value_at, vertex_at

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def intro():
    lottie, notes = convert(parse((FIXTURES / "valhalla-intro.comp").read_text()), fps=30)
    return lottie


def test_the_intro_converts_to_a_shape_layer_over_a_solid(intro):
    assert (intro["w"], intro["h"], intro["fr"], intro["op"]) == (1024, 1024, 30, 90)
    assert [(layer["nm"], layer["ty"]) for layer in intro["layers"]] == [("Render", 4), ("Ash", 1)]
    assert intro["layers"][1]["sc"] == "#141414"


# What Fusion itself reports for these inputs in Resolve 21.1 (Tool.GetInput(name, frame)).
FUSION_FEATHER1_ROTATION = {26: 38.0, 28: 33.361, 30: 28.096, 32: 22.519, 34: 16.941, 36: 11.676, 38: 7.037,
                            40: 3.336, 42: 0.886, 44: 0.0}
FUSION_DIAMOND_SIZE = {30: 0.0, 32: 0.224, 34: 0.4807, 36: 0.7375, 38: 0.9615, 40: 1.1199, 42: 1.18, 44: 1.1519,
                       46: 1.09, 48: 1.0281, 50: 1.0}


def test_keyframes_play_back_at_fusions_values(intro):
    rotation = transform_of(find(intro, "Feather1"))["r"]
    for frame, fusion in FUSION_FEATHER1_ROTATION.items():
        assert value_at(rotation, frame) == pytest.approx(-fusion, abs=1e-3)  # Lottie turns clockwise
    # Size scales the diamond's polyline (not its group, which would also scale an outline's width).
    path = next(item for item in find(intro, "Diamond")["it"] if item["ty"] == "sh")["ks"]
    full = vertex_at(path, 50)  # Size is 1 from frame 50
    for frame, fusion in FUSION_DIAMOND_SIZE.items():
        v = vertex_at(path, frame)
        assert v[0] == pytest.approx(full[0] * fusion, abs=1e-2) and v[1] == pytest.approx(full[1] * fusion, abs=1e-2)
    assert len(path["k"]) == 3  # still the three keyframes Fusion has, not sampled


def test_keyframes_convert_exactly_without_sampling(intro):
    rotation = transform_of(find(intro, "Feather1"))["r"]
    assert len(rotation["k"]) == 2


def test_fusion_draws_its_highest_input_on_top(intro):
    logo = find(intro, "Logo")
    assert [item["nm"] for item in logo["it"]] == ["Wordmark", "Diamond", "RightWing", "LeftWing",
                                                   "Logo transform"]


def test_a_mirroring_stransform_scales_by_minus_one(intro):
    mirror = transform_of(find(intro, "RightWing"))
    assert mirror["s"]["k"] == [-100, 100]
    assert find(find(intro, "RightWing"), "Feather1") is not None  # one output feeding two tools: drawn twice


def test_coordinates_go_from_shape_units_to_pixels(intro):
    diamond = transform_of(find(intro, "Diamond"))
    center = (-0.000098, 0.09375)  # the Diamond's Center in the comp, in shape units
    assert diamond["p"]["k"] == pytest.approx([512 + center[0] * 1024, 512 - center[1] * 1024])


def comp_with(tools: str) -> str:
    return ("Composition { RenderRange = { 0, 9 }, GlobalRange = { 0, 9 }, Tools = {\n" + tools +
            '\nOut = Merge { Inputs = { Foreground = Input { SourceOp = "Render", Source = "Output" } } },'
            '\nMediaOut1 = Saver { Inputs = { Index = Input { Value = "0" }, '
            'Input = Input { SourceOp = "Out", Source = "Output" } } },\n} }')


def test_every_problem_is_listed_not_just_the_first():
    text = comp_with('Blob = sBlobby { },'
                     'Twist = sPolygon { Inputs = { XRotation = Input { Value = 30 }, '
                     'Polyline = Input { Value = Polyline { Closed = true, Points = { { X = 0, Y = 0 } } } } } },'
                     'Both = sMerge { Inputs = { Input1 = Input { SourceOp = "Blob", Source = "Output" }, '
                     'Input2 = Input { SourceOp = "Twist", Source = "Output" } } },'
                     'Render = sRender { Inputs = { Input = Input { SourceOp = "Both", Source = "Output" } } },')
    problems = check(parse(text))
    assert len(problems) == 2
    assert any("sBlobby" in p for p in problems) and any("Twist.XRotation" in p for p in problems)
    with pytest.raises(ConversionError) as e:
        convert(parse(text))
    assert e.value.problems == problems


SPIN = ('Spin = sPolygon { Inputs = { ZRotation = Input { SourceOp = "Wobble", Source = "Value" }, '
        'Center = Input { Value = { 0.1, 0 }, Expression = "Point(time / 100, 0)" }, '
        'Polyline = Input { Value = Polyline { Closed = true, Points = { { X = 0, Y = 0 }, { X = 0.1, Y = 0 }, '
        '{ X = 0, Y = 0.1 } } } } } },'
        'Wobble = Perturb { },'
        'Render = sRender { Inputs = { Input = Input { SourceOp = "Spin", Source = "Output" } } },')


def test_expressions_and_modifiers_need_fusions_values():
    comp = parse(comp_with(SPIN))
    assert sorted(needs_samples(comp)) == ["Spin.Center", "Spin.ZRotation"]
    problems = sorted(check(comp))
    assert problems[0].startswith("Spin.Center: driven by the expression `Point(time / 100, 0)`")
    assert problems[1].startswith("Spin.ZRotation: driven by Wobble (Perturb), which only Fusion can evaluate")


def test_sampled_values_become_a_keyframe_per_frame():
    samples = {"Spin.ZRotation": [f * 3.0 for f in range(10)], "Spin.Center": [[f / 100, 0.0] for f in range(10)]}
    lottie, _ = convert(parse(comp_with(SPIN)), samples=samples)
    tr = transform_of(find(lottie, "Spin"))
    assert len(tr["r"]["k"]) == 10
    assert value_at(tr["r"], 4) == pytest.approx(-12.0)
    assert value_at(tr["p"], 5) == pytest.approx(1920 / 2 + 0.05 * 1920)  # a comp without a frame format is 1920 wide


def test_samples_must_cover_every_frame():
    samples = {"Spin.ZRotation": [0.0] * 3, "Spin.Center": [[0.0, 0.0]] * 10}
    assert check(parse(comp_with(SPIN)), samples=samples) == ["Spin.ZRotation: 3 samples for 10 frames"]


def test_a_transformed_merge_is_refused():
    text = comp_with('Render = sRender { },').replace(
        'Foreground = Input', 'Size = Input { Value = 0.5 }, Foreground = Input')
    assert check(parse(text)) == ["Out.Size: scaling a Merge is not supported"]


@pytest.fixture(scope="module")
def primitives():
    return {name: convert(parse((FIXTURES / f"{name}.comp").read_text()), fps=30)[0]
            for name in ("rectangles", "ellipses", "stars", "outlines", "write-on")}


def path_of(lottie, name):
    return next(item for item in find(lottie, name)["it"] if item["ty"] == "sh")["ks"]


def test_a_size_animated_by_one_input_stays_keyframed(primitives):
    assert len(path_of(primitives["rectangles"], "Growing")["k"]) == 2  # Width eases from 0.05 to 0.6
    assert len(path_of(primitives["ellipses"], "Breathing")["k"]) == 3
    assert len(path_of(primitives["stars"], "Pulsing")["k"]) == 2  # Depth


def test_rotation_and_position_go_to_the_group_not_the_path(primitives):
    growing = transform_of(find(primitives["rectangles"], "Growing"))
    assert growing["r"]["a"] == 1 and growing["p"]["k"] == pytest.approx([256, 256 + 0.2 * 512])


def test_outlines_keep_fusions_joins_caps_and_width(primitives):
    def outline(name):
        return next(item for item in find(primitives["outlines"], name)["it"] if item["ty"] == "st")

    assert (outline("Bevel")["lj"], outline("Bevel")["lc"]) == (3, 1)  # bevel join, butt cap
    assert (outline("Round")["lj"], outline("Round")["lc"]) == (1, 3)  # miter join, square cap
    assert (outline("Thick")["lj"], outline("Thick")["lc"]) == (2, 2)  # round join, round cap
    assert outline("Frame")["w"]["k"] == pytest.approx(0.02 * 512)


def test_write_on_becomes_a_trim(primitives):
    trim = next(item for item in find(primitives["write-on"], "Sliding")["it"] if item["ty"] == "tm")
    assert trim["o"]["a"] == 1 and trim["e"]["k"] == pytest.approx(0.3 * (100 - 0.01) + 0.01)


# What Fusion itself reports for the stepped fixture's inputs at frames 0 to 20, in Resolve 21.2.
FUSION_STEPPED = {
    "Hop.Translate.X": [-0.3] * 3 + [-0.1] * 5 + [0.1] * 5 + [0.3] * 5 + [0.0] * 3,
    "Hop.Translate.Y": [0.32] * 3 + [0.38] * 5 + [0.32] * 5 + [0.38] * 5 + [0.32] * 3,
    "Grow.Width": [0.05] * 4 + [0.15] * 5 + [0.25] * 5 + [0.35] * 7,
    "Snap.Height": [0.05] + [0.2] * 8 + [0.1] * 12,  # Step Out: the next key's value from the frame after a key
    "Turn.Angle": [0.0, 1.7187, 6.2499, 12.6562, 20.0, 27.3438, 33.7501, 38.2813, 40.0, 40.0, 40.0, 40.0, 40.0, 40.0,
                   90.0, 92.963, 100.3704, 110.0, 119.6296, 127.037, 130.0],  # eased, held from 8 to 14, eased
    "Light.Red": [0.9] * 7 + [0.2] * 5 + [0.93] * 9,
    "Light.Green": [0.35] * 7 + [0.75] * 5 + [0.9] * 9,
    "Light.Blue": [0.2] * 7 + [0.7] * 5 + [0.85] * 9,
    "Light.Opacity": [1.0] + [0.4] * 20,
}


@pytest.fixture(scope="module")
def stepped():
    return convert(parse((FIXTURES / "stepped.comp").read_text()), fps=30)


def extent(path, frame, dim):
    """How far a keyframed path reaches from its centre along one axis: half its width or height."""
    return max(abs(vertex_at(path, frame, i)[dim]) for i in range(len(path["k"][0]["s"][0]["v"])))


def test_stepped_keys_play_back_at_fusions_values(stepped):
    lottie, _ = stepped
    hop, turn, light = (transform_of(find(lottie, name)) for name in ("Hop", "Turn", "Light"))
    fill = next(item for item in find(lottie, "Light")["it"] if item["ty"] == "fl")
    for frame in range(21):
        def fusion(name):
            return FUSION_STEPPED[name][frame]

        assert value_at(hop["p"], frame, 0) == pytest.approx(256 + fusion("Hop.Translate.X") * 512)
        assert value_at(hop["p"], frame, 1) == pytest.approx(256 - fusion("Hop.Translate.Y") * 512)
        assert extent(path_of(lottie, "Grow"), frame, 0) == pytest.approx(fusion("Grow.Width") * 512 / 2)
        assert extent(path_of(lottie, "Snap"), frame, 1) == pytest.approx(fusion("Snap.Height") * 512 / 2)
        assert value_at(turn["r"], frame) == pytest.approx(-fusion("Turn.Angle"), abs=1e-3)
        for dim, channel in enumerate(("Red", "Green", "Blue")):
            assert value_at(fill["c"], frame, dim) == pytest.approx(fusion(f"Light.{channel}"))
        assert value_at(light["o"], frame) == pytest.approx(fusion("Light.Opacity") * 100)


def holds(prop):
    return [(k["t"], bool(k.get("h"))) for k in prop["k"]]


def test_stepped_keys_become_hold_keyframes_not_samples(stepped):
    lottie, _ = stepped
    hop = transform_of(find(lottie, "Hop"))["p"]  # X and Y step together: one hold keyframe for both
    assert holds(hop) == [(0, True), (3, True), (8, True), (13, True), (18, False)]
    assert all("o" not in k and "i" not in k for k in hop["k"])
    assert holds(path_of(lottie, "Grow")) == [(0, True), (4, True), (9, True), (14, False)]
    turn = transform_of(find(lottie, "Turn"))["r"]
    assert holds(turn) == [(0, False), (8, True), (14, False), (20, False)]
    assert "o" in turn["k"][0] and "o" not in turn["k"][1] and "o" in turn["k"][2]


def test_step_out_jumps_on_the_frame_after_the_key_before(stepped):
    lottie, notes = stepped
    # Fusion jumps straight after a key; a Lottie hold jumps on a keyframe, so the first frame after gets one.
    assert holds(path_of(lottie, "Snap")) == [(0, True), (1, True), (8, True), (9, True), (16, False)]
    assert holds(transform_of(find(lottie, "Light"))["o"]) == [(0, True), (1, True), (17, False)]
    assert [n for n in notes if n.startswith("Step Out")] == [
        "Step Out: the jump lands on the next whole frame (Fusion jumps straight after the key before)"]


def turning(flags, second=10):
    """A bar whose Angle goes 0.1, 0.5, 0.9 over three keys, the middle one carrying `flags`."""
    return parse(comp_with(
        'Bar = sRectangle { Inputs = { Angle = Input { SourceOp = "BarAngle", Source = "Value" } } },'
        f'BarAngle = BezierSpline {{ KeyFrames = {{ [0] = {{ 0.1 }}, [{second}] = {{ 0.5, Flags = {{ {flags} }} }}, '
        '[20] = { 0.9 } } },'
        'Render = sRender { Inputs = { Input = Input { SourceOp = "Bar", Source = "Output" } } },'))


def angles(comp):
    rotation = transform_of(find(convert(comp)[0], "Bar"))["r"]
    return rotation, [round(-value_at(rotation, frame), 4) for frame in range(10)]


def test_a_flag_steps_the_segment_that_ends_at_its_key():
    # Fusion's values for these keys in Resolve 21.2: the flag sits on the key at 10 and changes frames 1 to 9.
    assert angles(turning("StepIn = true"))[1] == [0.1] * 10
    assert angles(turning("StepOut = true"))[1] == [0.1] + [0.5] * 9
    rotation, values = angles(turning("StepOut = true", second=1))
    assert values[:2] == [0.1, 0.5]
    assert holds(rotation) == [(0, True), (1, False), (20, False)]  # the next key is the next frame: no extra


def test_linear_wins_over_step_in_which_wins_over_step_out():
    # As Fusion reads keys carrying several flags (and rewrites them when it saves).
    rotation, values = angles(turning("Linear = true, StepIn = true"))
    assert values == pytest.approx([0.1 + 0.04 * frame for frame in range(10)])
    assert holds(rotation) == [(0, False), (10, False), (20, False)]
    assert angles(turning("StepIn = true, StepOut = true"))[1] == [0.1] * 10


def test_a_property_stepping_on_one_axis_and_easing_on_the_other_is_sampled():
    comp = parse(comp_with(
        'Box = sRectangle { Inputs = { ["Translate.X"] = Input { SourceOp = "BoxX", Source = "Value" }, '
        '["Translate.Y"] = Input { SourceOp = "BoxY", Source = "Value" } } },'
        'BoxX = BezierSpline { KeyFrames = { [0] = { 0 }, [8] = { 0.25, Flags = { StepIn = true } } } },'
        'BoxY = BezierSpline { KeyFrames = { [0] = { 0 }, [8] = { 0.25 } } },'
        'Render = sRender { Inputs = { Input = Input { SourceOp = "Box", Source = "Output" } } },'))
    lottie, notes = convert(comp)
    position = transform_of(find(lottie, "Box"))["p"]
    assert len(position["k"]) == 10 and any(n.startswith("sampled once per frame") for n in notes)
    for frame in range(10):  # a comp without a frame format is 1920 by 1080
        assert value_at(position, frame, 0) == pytest.approx(960 + (0.25 if frame >= 8 else 0) * 1920)
        assert value_at(position, frame, 1) == pytest.approx(540 - 0.25 * min(frame, 8) / 8 * 1920)
