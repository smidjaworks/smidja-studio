"""A plain *Save* made into the API graph ComfyUI's page would queue."""

from pathlib import Path

import pytest

from comfy_batch import NeedsNodeInfo, Unreadable, load_workflow, to_api

SAMPLES = Path(__file__).resolve().parents[3] / "samples" / "workflows"


def node(at: int, kind: str, *, inputs=(), outputs=(), named=None, **more) -> dict:
    return {
        "id": at,
        "type": kind,
        "mode": 0,
        "inputs": [{"name": n, "type": t, "link": link} for n, t, link in inputs],
        "outputs": [{"name": t, "type": t} for t in outputs],
        **({"widgets_values_named": named} if named is not None else {}),
        **more,
    }


def saved(nodes: list[dict], links: list[list]) -> dict:
    return {"nodes": nodes, "links": links}


def test_a_primitive_is_written_into_every_input_it_feeds_under_the_name_it_was_given():
    graph = load_workflow(SAMPLES / "audio_ace_step_1_5_text_to_song.json")

    assert set(graph) == {"97", "94", "78", "18", "98", "3", "47", "106"}
    assert graph["98"]["inputs"]["seconds"] == graph["94"]["inputs"]["duration"] == 120
    length = graph["98"]["_meta"]["shared"]["seconds"]
    assert length["label"] == "Song Duration"
    assert length == graph["94"]["_meta"]["shared"]["duration"]
    assert graph["3"]["inputs"]["positive"] == ["94", 0]
    assert "control_after_generate" not in graph["3"]["inputs"]


def test_a_subgraph_is_opened_and_its_instance_s_values_win_over_the_ones_inside():
    graph = load_workflow(SAMPLES / "audio_yue2_text_to_song.json")

    assert graph["10"]["inputs"]["audio"] == ["33:9", 0]
    assert graph["33:25"]["inputs"]["max_duration"] == 120  # 360 inside
    assert graph["33:31"]["inputs"]["value"] is True  # False inside
    assert graph["33:36"]["inputs"]["value"].startswith("Upbeat indie pop")
    assert graph["33:25"]["inputs"]["style"] == ["33:36", 0]
    assert graph["33:34"]["inputs"] == {"seed": 0}
    # One choice of the author's, two nodes that take it.
    mode = graph["33:24"]["_meta"]["shared"]["mode"]
    assert mode == graph["33:25"]["_meta"]["shared"]["mode"]


def test_a_bypassed_node_and_a_reroute_are_passed_through_and_a_muted_one_goes():
    graph = to_api(
        saved(
            [
                node(1, "Loader", outputs=["MODEL", "CLIP"], named={"name": "a"}),
                node(
                    2,
                    "Lora",
                    inputs=[("clip", "CLIP", 11), ("model", "MODEL", 10)],
                    outputs=["MODEL", "CLIP"],
                    named={"strength": 1},
                    mode=4,
                ),
                node(3, "Reroute", inputs=[("", "*", 12)], outputs=["MODEL"]),
                node(4, "Control", outputs=["CONTROL"], named={}, mode=2),
                node(5, "Note", widgets_values=["words"]),
                node(
                    6,
                    "Sampler",
                    inputs=[("model", "MODEL", 13), ("control", "CONTROL", 14)],
                    named={"steps": 8},
                ),
            ],
            [
                [10, 1, 0, 2, 1, "MODEL"],
                [11, 1, 1, 2, 0, "CLIP"],
                [12, 2, 0, 3, 0, "MODEL"],
                [13, 3, 0, 6, 0, "MODEL"],
                [14, 4, 0, 6, 1, "CONTROL"],
            ],
        )
    )

    assert set(graph) == {"1", "6"}
    assert graph["6"]["inputs"] == {"steps": 8, "model": ["1", 0]}


OLD = saved(
    [node(3, "KSampler", widgets_values=[42, "randomize", 20, 7.5, "euler"])],
    [],
)
INFO = {
    "KSampler": {
        "display_name": "K Sampler",
        "input": {
            "required": {
                "model": ["MODEL"],
                "seed": ["INT", {"control_after_generate": True}],
                "steps": ["INT", {}],
                "cfg": ["FLOAT", {}],
                "sampler_name": [["euler", "heun"], {}],
            }
        },
    },
    "CheckpointLoaderSimple": {"output": ["MODEL", "CLIP", "VAE"]},
}


def test_an_older_save_is_read_with_the_node_info():
    assert to_api(OLD, INFO)["3"] == {
        "class_type": "KSampler",
        "inputs": {"seed": 42, "steps": 20, "cfg": 7.5, "sampler_name": "euler"},
        "_meta": {"title": "K Sampler"},
    }


def test_an_older_save_without_the_node_info_says_which_nodes_it_is_about():
    with pytest.raises(NeedsNodeInfo) as refused:
        to_api(OLD)
    assert refused.value.classes == ["KSampler"]


def older(kind: str, spec: dict, values: list, **more) -> dict:
    """What an older save of one node of a class with these inputs is read as."""
    info = {kind: {"input": {"required": spec}}, "Loader": {"output": ["AUDIO"]}}
    return to_api(saved([node(1, kind, widgets_values=values, **more)], []), info)["1"]["inputs"]


RESIZE = {
    "input": ["COMFY_MATCHTYPE_V3", {}],
    "resize_type": [
        "COMFY_DYNAMICCOMBO_V3",
        {
            "options": [
                {"key": "match", "inputs": {}},
                {"key": "scale", "inputs": {"required": {"multiplier": ["FLOAT", {}]}}},
                {
                    "key": "size",
                    "inputs": {
                        "required": {
                            "like": ["IMAGE,MASK", {}],
                            "crop": ["COMBO", {"options": ["disabled", "center"]}],
                        }
                    },
                },
            ]
        },
    ],
    "scale_method": ["COMBO", {"options": ["area", "lanczos"]}],
}


@pytest.mark.parametrize(
    ("spec", "values"),
    [
        (RESIZE, ["scale", "lanczos"]),  # the option was given its setting since
        (RESIZE, ["size", "lanczos", "center"]),  # a word, and none of the brought choices
        (RESIZE, ["stretch", 0.5, "lanczos"]),  # an option that is gone: what it brought, unknown
        (RESIZE, ["scale", 0.5, "lanczos", 7]),
        ({"model": ["MODEL", {}]}, [{}, {"lora": "fox.safetensors"}]),  # rows no input names
        ({"points": ["POINTS", {"default": ""}], "size": ["INT", {}]}, ["[]", 4]),
        ({"steps": ["INT", {}], "name": ["STRING", {}]}, ["a", 4]),  # not where they were saved
    ],
    ids=[
        "a setting short",
        "another setting",
        "option gone",
        "left over after a choice",
        "left over",
        "widget of a pack",
        "other places",
    ],
)
def test_an_older_save_whose_values_cannot_be_placed_is_refused_by_node(spec, values):
    sockets = [("input", "IMAGE", None), ("model", "MODEL", None)]
    with pytest.raises(Unreadable, match="API Format") as refused:
        older("Odd", spec, values, inputs=sockets)
    assert refused.value.node == "Odd"


def choice(**options: dict) -> list:
    said = [{"key": key, "inputs": inputs} for key, inputs in options.items()]
    return ["COMFY_DYNAMICCOMBO_V3", {"options": said}]


def test_a_choice_is_followed_by_the_settings_of_the_option_saved():
    sockets = [("input", "IMAGE", None)]
    assert older("Resize", RESIZE, ["scale", 0.5, "lanczos"], inputs=sockets) == {
        "resize_type": "scale",
        "resize_type.multiplier": 0.5,
        "scale_method": "lanczos",
    }
    # What an option takes over a wire has no value among them.
    wired = [*sockets, ("resize_type.like", "IMAGE,MASK", None)]
    assert older("Resize", RESIZE, ["size", "center", "area"], inputs=wired) == {
        "resize_type": "size",
        "resize_type.crop": "center",
        "scale_method": "area",
    }


def test_a_save_video_from_before_its_choices_brought_any_is_read_by_the_newest_one():
    encoding = choice(auto={}, custom={"required": {"crf": ["FLOAT", {"default": 18}]}})
    codec = choice(auto={}, h264={"optional": {"encoding": encoding}})
    spec = {"prefix": ["STRING", {}], "format": choice(auto={"required": {"codec": codec}})}
    read = {"prefix": "fox", "format": "auto", "format.codec": "h264"}
    assert older("SaveVideo", spec, ["fox", "auto", "h264"]) == read
    assert older("SaveVideo", spec, ["fox", "auto", "h264", "custom", 20]) == {
        **read,
        "format.codec.encoding": "custom",
        "format.codec.encoding.crf": 20,
    }


def test_a_required_setting_a_class_was_given_since_gets_the_value_the_page_would_show():
    spec = {
        "steps": ["INT", {}],
        "refine": ["INT", {"default": 3}],
        "mode": choice(fast={"required": {"skip": ["INT", {"default": 2}]}}, full={}),
        "name": ["STRING", {}],  # nothing to show: left for ComfyUI to say
    }
    assert older("Depth", spec, [8]) == {"steps": 8, "refine": 3, "mode": "fast", "mode.skip": 2}


def test_a_custom_combo_is_read_when_its_choice_is_where_it_says():
    spec = {"choice": ["COMBO", {"options": []}]}
    assert older("CustomCombo", spec, ["turbo", 1, "quality", "turbo", ""]) == {
        "choice": "turbo",
        "index": 1,
        "option1": "quality",
        "option2": "turbo",
        "option3": "",
    }
    with pytest.raises(Unreadable):
        older("CustomCombo", spec, ["turbo", 0, "quality", "turbo", ""])


def test_what_only_the_page_acts_on_is_stepped_over_in_an_older_save():
    sockets = [("input", "IMAGE", None)]
    assert older("Resize", RESIZE, ["match", "area"], inputs=sockets) == {
        "resize_type": "match",
        "scale_method": "area",
    }
    image = {"image": [["a.png"], {"image_upload": True}], "channel": [["red"], {}]}
    assert older("Load", image, ["a.png", "red", "image"]) == {"image": "a.png", "channel": "red"}
    number = {"value": ["INT", {"control_after_generate": True}], "step": ["INT", {}]}
    assert older("Number", number, [7, "fixed", 2]) == {"value": 7, "step": 2}
    # An input the class was given since: a wire's, by what other nodes hand on.
    assert older("Clip", {"audio": ["AUDIO", {}], "fps": ["FLOAT", {}]}, [24]) == {"fps": 24}


def test_a_helper_of_the_page_is_left_out_and_refused_once_a_node_is_wired_from_it():
    loader = node(1, "Loader", outputs=["MODEL"], named={"name": "a"})
    label = node(2, "Label (rgthree)")
    reroute = node(3, "Reroute (rgthree)", inputs=[("", "*", 10)], outputs=["*"])
    links = [[10, 1, 0, 3, 0, "*"], [11, 3, 0, 4, 0, "MODEL"]]

    assert set(to_api(saved([loader, label, reroute], links[:1]))) == {"1"}
    sampler = node(4, "Sampler", inputs=[("model", "MODEL", 11)], named={})
    with pytest.raises(Unreadable, match="Reroute"):
        to_api(saved([loader, reroute, sampler], links))


@pytest.mark.parametrize("kind", ["GetNode", "Anything Everywhere", "workflow>my group"])
def test_a_node_only_the_page_resolves_is_refused_by_name(kind):
    with pytest.raises(ValueError, match=kind):
        to_api(saved([node(1, kind, widgets_values=["x"])], []))
