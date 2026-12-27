import json
from pathlib import Path

import pytest

from comfy_batch.params import param_fields
from comfy_batch.workflow import (
    NodeMap,
    auto_map,
    drop_nodes,
    find_prompt_enhancer,
    find_source_images,
    inject,
    knob_node,
    load_workflow,
    resolve_overrides,
)


def txt2img() -> dict:
    """A plain checkpoint txt2img graph in API format."""
    return {
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "x.safetensors"}},
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 512, "height": 512, "batch_size": 1},
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": "a placeholder", "clip": ["4", 1]},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": "worst quality", "clip": ["4", 1]},
        },
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": 123,
                "steps": 20,
                "cfg": 7.0,
                "sampler_name": "euler",
                "scheduler": "normal",
                "denoise": 1.0,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "ComfyUI", "images": ["8", 0]},
        },
    }


def test_a_plain_txt2img_graph_maps_to_its_prompt_seed_and_size():
    node_map = auto_map(txt2img())

    assert node_map.sampler == "3"
    assert node_map.positive == "6"
    assert node_map.negative == "7"
    assert (node_map.seed_node, node_map.seed_widget) == ("3", "seed")
    assert node_map.latent == "5"


def test_the_positive_encoder_is_found_by_wiring_not_by_its_text():
    # Swap the text so it can't be told apart by string; wiring still decides.
    graph = txt2img()
    graph["6"]["inputs"]["text"] = "worst quality"
    graph["7"]["inputs"]["text"] = "a hero"

    node_map = auto_map(graph)

    assert node_map.positive == "6"  # still the sampler's positive input
    assert node_map.negative == "7"


def test_a_conditioning_chain_is_traced_back_to_the_encoder():
    graph = txt2img()
    # Insert a ControlNetApply between the positive encoder and the sampler.
    graph["12"] = {
        "class_type": "ControlNetApply",
        "inputs": {
            "conditioning": ["6", 0],
            "control_net": ["13", 0],
            "image": ["10", 0],
            "strength": 1.0,
        },
    }
    graph["3"]["inputs"]["positive"] = ["12", 0]

    assert auto_map(graph).positive == "6"


def test_an_img2img_graph_has_no_latent_size():
    graph = txt2img()
    del graph["5"]
    graph["10"] = {"class_type": "LoadImage", "inputs": {"image": "in.png"}}
    graph["11"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["4", 2]}}
    graph["3"]["inputs"]["latent_image"] = ["11", 0]

    assert auto_map(graph).latent is None


def test_the_sampler_that_feeds_saveimage_wins_over_a_stray_one():
    graph = txt2img()
    # A second sampler that goes nowhere near SaveImage.
    graph["30"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": 1,
            "model": ["4", 0],
            "positive": ["6", 0],
            "negative": ["7", 0],
            "latent_image": ["5", 0],
        },
    }

    assert auto_map(graph).sampler == "3"


def test_an_external_seed_node_is_followed():
    graph = txt2img()
    graph["20"] = {"class_type": "Seed", "inputs": {"seed": 999}}
    graph["3"]["inputs"]["seed"] = ["20", 0]

    node_map = auto_map(graph)
    assert (node_map.seed_node, node_map.seed_widget) == ("20", "seed")


def test_overrides_win_over_detection():
    node_map = auto_map(txt2img(), {"positive": "7", "seed": "3"})
    assert node_map.positive == "7"


def test_a_graph_with_no_sampler_is_refused():
    with pytest.raises(ValueError, match="no sampler"):
        auto_map({"9": {"class_type": "SaveImage", "inputs": {}}})


def test_inject_patches_a_copy_and_leaves_the_original_alone():
    graph = txt2img()
    node_map = auto_map(graph)

    patched = inject(graph, node_map, prompt="a red fox", seed=42, width=768, height=768)

    assert patched["6"]["inputs"]["text"] == "a red fox"
    assert patched["3"]["inputs"]["seed"] == 42
    assert (patched["5"]["inputs"]["width"], patched["5"]["inputs"]["height"]) == (768, 768)
    # the source graph is untouched
    assert graph["6"]["inputs"]["text"] == "a placeholder"
    assert graph["3"]["inputs"]["seed"] == 123


def test_param_fields_offers_the_sampler_knobs_and_the_negative_prompt():
    graph = txt2img()
    fields = param_fields(graph, auto_map(graph))

    by_widget = {f["widget"]: f for f in fields}
    # the sampler's literal widgets, typed from their values, on node 3
    assert by_widget["steps"] == {
        "node": "3",
        "widget": "steps",
        "label": "steps",
        "kind": "int",
        "options": None,
        "value": 20,
    }
    assert by_widget["cfg"]["kind"] == "float"
    assert by_widget["denoise"]["kind"] == "float"
    assert by_widget["sampler_name"]["kind"] == "string"  # free text without object_info
    # the negative prompt is last, as free text from node 7
    assert fields[-1] == {
        "node": "7",
        "widget": "text",
        "label": "negative",
        "kind": "text",
        "options": None,
        "value": "worst quality",
    }


def edit_encoders() -> dict:
    """Both prompts on Qwen-Image's edit encoder, which keeps its text in ``prompt``."""
    graph = txt2img()
    for node, words in (("6", "a placeholder"), ("7", "worst quality")):
        graph[node] = {
            "class_type": "TextEncodeQwenImageEditPlus",
            "inputs": {"prompt": words, "clip": ["4", 1], "vae": ["4", 2]},
        }
    return graph


@pytest.mark.parametrize("pinned", [None, {"negative": "7"}])
def test_a_negative_in_a_prompt_widget_is_mapped_and_offered(pinned):
    graph = edit_encoders()
    node_map = auto_map(graph, pinned)

    assert (node_map.negative, node_map.negative_widget) == ("7", "prompt")
    assert node_map.as_dict()["negative_widget"] == "prompt"
    negative = param_fields(graph, node_map)[-1]
    assert (negative["label"], negative["widget"]) == ("negative", "prompt")
    assert negative["value"] == "worst quality"


def test_param_fields_leaves_out_the_seed_and_the_wired_inputs():
    graph = txt2img()
    widgets = {f["widget"] for f in param_fields(graph, auto_map(graph))}

    assert "seed" not in widgets  # the batch's seed strategy drives it
    # model, positive, negative, latent_image are links, not literals
    assert widgets.isdisjoint({"model", "positive", "negative", "latent_image"})


def test_param_fields_types_enums_from_object_info():
    graph = txt2img()
    object_info = {
        "KSampler": {
            "input": {
                "required": {
                    "seed": ["INT", {}],
                    "steps": ["INT", {}],
                    "cfg": ["FLOAT", {}],
                    "sampler_name": [["euler", "dpmpp_2m"], {}],
                    "scheduler": [["normal", "karras"], {}],
                    "denoise": ["FLOAT", {}],
                }
            }
        }
    }
    fields = param_fields(graph, auto_map(graph), object_info)

    sampler = next(f for f in fields if f["widget"] == "sampler_name")
    assert sampler["kind"] == "enum"
    assert sampler["options"] == ["euler", "dpmpp_2m"]
    # object_info's order is kept (steps before cfg before sampler_name ...)
    sampler_widgets = [f["widget"] for f in fields if f["node"] == "3"]
    assert sampler_widgets == ["steps", "cfg", "sampler_name", "scheduler", "denoise"]


def test_param_fields_omits_the_negative_when_the_workflow_has_none():
    graph = txt2img()
    node_map = NodeMap(
        sampler="3",
        positive="6",
        negative=None,
        seed_node="3",
        seed_widget="seed",
        latent="5",
    )
    assert all(f["label"] != "negative" for f in param_fields(graph, node_map))


def test_resolve_overrides_keeps_present_widgets_and_reports_the_rest():
    graph = txt2img()
    patch, skipped = resolve_overrides(
        graph, {"3": {"steps": 30, "model": "x.safetensors", "nope": 1}}
    )

    assert patch == {"3": {"steps": 30}}  # model is a link, nope is absent
    assert sorted(skipped) == ["3.model", "3.nope"]


def test_inject_applies_the_extra_patch_over_the_saved_values():
    graph = txt2img()
    node_map = auto_map(graph)

    patched = inject(
        graph, node_map, prompt="a fox", seed=1, extra={"3": {"steps": 40, "cfg": 5.5}}
    )

    assert patched["3"]["inputs"]["steps"] == 40
    assert patched["3"]["inputs"]["cfg"] == 5.5
    assert graph["3"]["inputs"]["steps"] == 20  # the source graph is untouched


@pytest.mark.parametrize("data", [{"nodes": [], "links": []}, {}, [], {"3": {"inputs": {}}}])
def test_load_workflow_rejects_what_is_no_workflow(tmp_path, data):
    ui = tmp_path / "ui.json"
    ui.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="workflow"):
        load_workflow(ui)


def img2img() -> dict:
    graph = txt2img()
    graph["10"] = {
        "class_type": "LoadImage",
        "inputs": {"image": "example.png", "upload": "image"},
        "_meta": {"title": "the character"},
    }
    graph["11"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["4", 2]}}
    graph["3"]["inputs"]["latent_image"] = ["11", 0]
    return graph


def test_load_image_nodes_are_found_with_their_title_and_saved_file():
    assert find_source_images(img2img()) == [
        {
            "node": "10",
            "widget": "image",
            "label": "the character",
            "value": "example.png",
            "role": None,
            "position": None,
        }
    ]


def test_a_workflow_with_no_load_image_node_has_no_source_images():
    assert find_source_images(txt2img()) == []


def test_an_untitled_node_gets_a_label_from_its_id_and_a_wired_image_is_skipped():
    graph = img2img()
    del graph["10"]["_meta"]
    graph["12"] = {"class_type": "LoadImage", "inputs": {"image": ["10", 0]}}

    found = find_source_images(graph)

    assert [f["label"] for f in found] == ["source image 10"]


def test_the_source_image_widget_can_be_overridden_like_any_other_literal():
    patch, skipped = resolve_overrides(img2img(), {"10": {"image": "mine.png"}})

    assert patch == {"10": {"image": "mine.png"}} and skipped == []


def custom_sampler_video() -> dict:
    """A graph shaped like ComfyUI's MiniMax H3 template: a custom sampler whose prompt is on
    the image-to-video node (``prompt``, not ``text``), behind a BasicGuider; a seed wired
    from a seed node into RandomNoise; steps on BasicScheduler; size wired from a selector."""
    return {
        "92": {
            "class_type": "SaveVideo",
            "inputs": {"filename_prefix": "video/H3", "video": ["91", 0]},
        },
        "91": {"class_type": "CreateVideo", "inputs": {"fps": 24, "images": ["10", 0]}},
        "10": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["11", 0]}},
        "11": {"class_type": "VAELoader", "inputs": {"vae_name": "h3_vae.safetensors"}},
        "115": {
            "class_type": "ResolutionSelector",
            "inputs": {"aspect_ratio": "1:1 (Square)", "megapixels": 0.5},
        },
        "121": {"class_type": "SeedNode", "inputs": {"seed": 1015}},
        "15": {"class_type": "RandomNoise", "inputs": {"noise_seed": ["121", 0]}},
        "17": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "9": {
            "class_type": "BasicScheduler",
            "inputs": {"scheduler": "simple", "steps": 20, "denoise": 1, "model": ["6", 0]},
        },
        "6": {"class_type": "UNETLoader", "inputs": {"unet_name": "h3.safetensors"}},
        "104": {
            "class_type": "MiniMaxH3ImageToVideo",
            "inputs": {
                "prompt": "a fox girl bows",
                "width": ["115", 0],
                "height": ["115", 1],
                "length": 101,
                "clip": ["13", 0],
                "vae": ["11", 0],
            },
        },
        "13": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": "qwen3vl.safetensors", "type": "minimax"},
        },
        "16": {
            "class_type": "BasicGuider",
            "inputs": {"model": ["6", 0], "conditioning": ["104", 0]},
        },
        "14": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {
                "noise": ["15", 0],
                "guider": ["16", 0],
                "sampler": ["17", 0],
                "sigmas": ["9", 0],
                "latent_image": ["104", 1],
            },
        },
    }


def test_a_custom_sampler_s_prompt_is_found_through_its_guider_on_a_prompt_widget():
    node_map = auto_map(custom_sampler_video())

    assert (node_map.sampler, node_map.positive, node_map.positive_widget) == (
        "14",
        "104",
        "prompt",
    )
    assert node_map.negative is None


def test_a_seed_wired_from_a_seed_node_is_set_on_that_node():
    node_map = auto_map(custom_sampler_video())

    assert (node_map.seed_node, node_map.seed_widget) == ("121", "seed")


def test_a_size_wired_from_a_selector_is_not_one_to_set():
    assert auto_map(custom_sampler_video()).latent is None


def test_a_custom_sampler_offers_the_knobs_of_its_sampler_and_scheduler_nodes():
    graph = custom_sampler_video()

    fields = param_fields(graph, auto_map(graph))

    assert [(f["node"], f["widget"]) for f in fields] == [
        ("17", "sampler_name"),
        ("9", "scheduler"),
        ("9", "steps"),
        ("9", "denoise"),
    ]


def test_inject_writes_the_prompt_to_the_widget_the_node_holds_it_in():
    graph = custom_sampler_video()

    patched = inject(graph, auto_map(graph), prompt="a fox girl waves", seed=7)

    assert (
        patched["104"]["inputs"]["prompt"] == "a fox girl waves"
        and "text" not in patched["104"]["inputs"]
    )
    assert patched["121"]["inputs"]["seed"] == 7
    assert patched["15"]["inputs"]["noise_seed"] == ["121", 0]


def test_a_pinned_positive_node_keeps_the_widget_it_holds_its_prompt_in():
    node_map = auto_map(custom_sampler_video(), {"positive": "104"})

    assert node_map.positive_widget == "prompt"


def test_a_knob_is_set_on_the_node_that_holds_it():
    graph = custom_sampler_video()
    node_map = auto_map(graph)

    assert knob_node(graph, node_map, "steps") == "9"
    assert knob_node(graph, node_map, "sampler_name") == "17"
    assert knob_node(graph, node_map, "cfg") == "14"


def music_graph() -> dict:
    """A graph shaped like ComfyUI's MiniMax Music 3 template: the KSampler's positive comes
    from an encoder that holds the prompt as ``caption`` beside the ``lyrics``; the negative is
    that conditioning zeroed out; the seed is wired from a seed node into both."""
    return {
        "35": {"class_type": "SaveAudioAdvanced", "inputs": {"format": "mp3", "audio": ["12", 0]}},
        "6": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": "minimax_music3_dit_fp16.safetensors"},
        },
        "3": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": "music3_te.safetensors", "type": "minimax"},
        },
        "7": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_music3_dav.safetensors"}},
        "38": {"class_type": "SeedNode", "inputs": {"seed": 955234720007667}},
        "13": {
            "class_type": "MiniMaxMusic3TextEncode",
            "inputs": {
                "caption": "a boss battle theme",
                "lyrics": "",
                "seed": ["38", 0],
                "max_duration": 60,
                "cfg_scale": 1.7,
                "top_k": 50,
                "clip": ["3", 0],
            },
        },
        "10": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["13", 0]}},
        "15": {
            "class_type": "EmptyMiniMaxMusic3LatentAudio",
            "inputs": {"seconds": ["13", 1], "batch_size": 1},
        },
        "9": {
            "class_type": "KSampler",
            "inputs": {
                "seed": ["38", 0],
                "steps": 30,
                "cfg": 1.7,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1,
                "model": ["6", 0],
                "positive": ["13", 0],
                "negative": ["10", 0],
                "latent_image": ["15", 0],
            },
        },
        "12": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["9", 0], "vae": ["7", 0]}},
    }


def test_a_music_encoder_s_caption_is_the_prompt_and_its_lyrics_a_second_text():
    node_map = auto_map(music_graph())

    assert (node_map.positive, node_map.positive_widget, node_map.lyrics_widget) == (
        "13",
        "caption",
        "lyrics",
    )
    assert (node_map.seed_node, node_map.seed_widget) == ("38", "seed")
    assert node_map.latent is None


def test_a_negative_that_zeroes_the_positive_is_no_negative():
    assert auto_map(music_graph()).negative is None


def test_inject_writes_the_lyrics_beside_the_caption_and_keeps_the_saved_ones_without():
    graph = music_graph()
    node_map = auto_map(graph)

    sung = inject(graph, node_map, prompt="a calm harp theme", seed=3, lyrics="[intro]\n[outro]")
    kept = inject(graph, node_map, prompt="a calm harp theme", seed=3)

    assert sung["13"]["inputs"]["caption"] == "a calm harp theme"
    assert sung["13"]["inputs"]["lyrics"] == "[intro]\n[outro]"
    assert kept["13"]["inputs"]["lyrics"] == ""


def test_a_picture_graph_takes_no_lyrics():
    graph = txt2img()
    node_map = auto_map(graph)

    assert node_map.lyrics_widget is None
    assert inject(graph, node_map, prompt="a fox", seed=1, lyrics="la la") == inject(
        graph, node_map, prompt="a fox", seed=1
    )


# The real ComfyUI exports the repository keeps (samples/workflows/README.md).
SAMPLES = Path(__file__).resolve().parents[3] / "samples" / "workflows"


def test_the_qwen_edit_template_sends_its_prompt_through_an_enhancer_that_can_be_skipped():
    graph = load_workflow(SAMPLES / "image_qwen_image_2_1_edit.json")
    node_map = auto_map(graph)

    found = find_prompt_enhancer(graph, node_map)

    assert node_map.positive == "459:500"  # the enhancer's own prompt
    assert found == {"node": "459:484", "widget": "switch", "bypass": False, "text": "on_false"}
    patch, skipped = resolve_overrides(graph, {"459:484": {"switch": False, "on_false": "x"}})
    assert skipped == [] and patch == {"459:484": {"switch": False, "on_false": "x"}}


def test_a_plain_graph_has_no_enhancer():
    graph = txt2img()
    assert find_prompt_enhancer(graph, auto_map(graph)) is None


def test_the_qwen_edit_template_has_a_picture_to_edit_and_a_reference():
    graph = load_workflow(SAMPLES / "image_qwen_image_2_1_edit.json")

    found = {s["node"]: (s["role"], s["position"]) for s in find_source_images(graph)}

    # 470 feeds the encoder's first picture (and sets the result's size); 475 only its second.
    assert found == {"470": ("edit", 1), "475": ("reference", 2)}


def test_a_dropped_reference_takes_every_wire_from_it_along():
    graph = load_workflow(SAMPLES / "image_qwen_image_2_1_edit.json")

    dropped = drop_nodes(graph, ["475"])

    assert "475" not in dropped and "475" in graph  # the graph given is left as it was
    encoder = dropped["459:474"]["inputs"]
    assert "images.image_2" not in encoder and encoder["images.image_1"] == ["470", 0]
    assert {k: v for k, v in dropped["459:485"]["inputs"].items() if isinstance(v, list)} == {
        "images.image0": ["470", 0]
    }
    links = [v for node in dropped.values() for v in node["inputs"].values() if isinstance(v, list)]
    assert not any(str(v[0]) == "475" for v in links)


def test_the_only_picture_an_encoder_reads_is_the_one_to_edit_whatever_its_slot():
    graph = img2img()
    graph["12"] = {"class_type": "Encoder", "inputs": {"images.image_2": ["10", 0]}}

    assert [(s["role"], s["position"]) for s in find_source_images(graph)] == [("edit", 2)]
