"""A video pipeline's own knobs, read from where its graph holds them: the MiniMax H3 template
(size from a resolution selector, length as a titled duration in seconds snapped by a math
node), a Wan-style graph (size and frames typed into the latent), and a picture graph."""

from __future__ import annotations

import json

from conftest import SAMPLES, WORKFLOW

from asset_workbench.services.media_knobs import frames_for, media_knobs

H3 = SAMPLES / "workflows" / "video_minimax_h3_image_to_video.json"


def _h3() -> dict:
    return json.loads(H3.read_text(encoding="utf-8"))


def _wan() -> dict:
    graph = json.loads(json.dumps(WORKFLOW))
    del graph["9"]
    graph["5"] = {
        "class_type": "EmptyHunyuanLatentVideo",
        "inputs": {"width": 832, "height": 480, "length": 81, "batch_size": 1},
    }
    graph["12"] = {
        "class_type": "VHS_VideoCombine",
        "inputs": {"images": ["8", 0], "frame_rate": 16},
    }
    return graph


def test_the_h3_template_s_knobs_are_its_selector_its_duration_its_scheduler_and_its_frame_rate():
    knobs = media_knobs(_h3())

    assert knobs["size"]["mode"] == "aspect" and knobs["size"]["node"] == "115"
    assert (
        knobs["size"]["aspect"]["value"] == "1:1 (Square)"
        and knobs["size"]["megapixels"]["value"] == 0.5
    )
    assert knobs["duration"]["node"] == "105:111" and knobs["duration"]["value"] == 4
    assert knobs["duration"]["snap"] == {"per_second": 24.0, "min": 5, "step": 17}
    assert knobs["frames"] is None
    assert (knobs["fps"]["node"], knobs["fps"]["value"]) == ("105:91", 24)
    assert (knobs["steps"]["node"], knobs["steps"]["value"]) == ("105:9", 20)


def test_the_aspect_ratios_offered_are_comfyui_s_own_when_it_answers():
    info = {
        "ResolutionSelector": {
            "input": {"required": {"aspect_ratio": [["1:1 (Square)", "16:9 (Widescreen)"]]}}
        }
    }

    knobs = media_knobs(_h3(), info)

    assert knobs["size"]["aspect"]["options"] == ["1:1 (Square)", "16:9 (Widescreen)"]


def test_a_duration_becomes_h3_s_legal_frame_counts():
    snap = {"per_second": 24.0, "min": 5, "step": 17}

    assert [frames_for(s, snap) for s in (0.1, 4, 10, 15)] == [5, 107, 243, 362]
    assert all(frames_for(s, snap) % 17 == 5 for s in (1, 2.5, 7))


def test_a_wan_style_graph_has_its_size_and_frames_on_its_latent_and_a_frame_rate_on_its_combiner():
    knobs = media_knobs(_wan())

    assert knobs["size"] == {
        "mode": "wh",
        "node": "5",
        "source": "EmptyHunyuanLatentVideo",
        "width": 832,
        "height": 480,
    }
    assert knobs["duration"] is None
    assert (knobs["frames"]["node"], knobs["frames"]["widget"], knobs["frames"]["value"]) == (
        "5",
        "length",
        81,
    )
    assert knobs["fps"]["value"] == 16 and knobs["steps"]["node"] == "3"


def test_a_wired_length_and_an_untitled_primitive_are_not_knobs():
    graph = _wan()
    graph["20"] = {"class_type": "PrimitiveInt", "inputs": {"value": 81}, "_meta": {"title": "Int"}}
    graph["5"]["inputs"]["length"] = ["20", 0]

    knobs = media_knobs(graph)

    assert knobs["duration"] is None and knobs["frames"] is None


def test_a_picture_graph_has_only_its_size_and_steps():
    knobs = media_knobs(json.loads(json.dumps(WORKFLOW)))

    assert knobs["size"]["mode"] == "wh" and knobs["duration"] is None and knobs["frames"] is None
    assert knobs["fps"] is None and knobs["steps"]["value"] == 20
