import json

import pytest

from comfy_batch.workflow import (
    NodeMap,
    auto_map,
    find_source_images,
    inject,
    load_workflow,
    param_fields,
    resolve_overrides,
)


def txt2img() -> dict:
    """A plain checkpoint txt2img graph in API format."""
    return {
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "x.safetensors"}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "a placeholder", "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "worst quality", "clip": ["4", 1]}},
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": 123, "steps": 20, "cfg": 7.0, "sampler_name": "euler",
                "scheduler": "normal", "denoise": 1.0,
                "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "ComfyUI", "images": ["8", 0]}},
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
        "inputs": {"conditioning": ["6", 0], "control_net": ["13", 0], "image": ["10", 0], "strength": 1.0},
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
            "seed": 1, "model": ["4", 0], "positive": ["6", 0],
            "negative": ["7", 0], "latent_image": ["5", 0],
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
        "node": "3", "widget": "steps", "label": "steps",
        "kind": "int", "options": None, "value": 20,
    }
    assert by_widget["cfg"]["kind"] == "float"
    assert by_widget["denoise"]["kind"] == "float"
    assert by_widget["sampler_name"]["kind"] == "string"  # free text without object_info
    # the negative prompt is last, as free text from node 7
    assert fields[-1] == {
        "node": "7", "widget": "text", "label": "negative",
        "kind": "text", "options": None, "value": "worst quality",
    }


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
        sampler="3", positive="6", negative=None,
        seed_node="3", seed_widget="seed", latent="5",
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


def test_load_workflow_rejects_a_ui_format_export(tmp_path):
    ui = tmp_path / "ui.json"
    ui.write_text(json.dumps({"nodes": [], "links": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="API-format"):
        load_workflow(ui)


def img2img() -> dict:
    graph = txt2img()
    graph["10"] = {"class_type": "LoadImage", "inputs": {"image": "example.png", "upload": "image"},
                   "_meta": {"title": "the character"}}
    graph["11"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["4", 2]}}
    graph["3"]["inputs"]["latent_image"] = ["11", 0]
    return graph


def test_load_image_nodes_are_found_with_their_title_and_saved_file():
    assert find_source_images(img2img()) == [
        {"node": "10", "widget": "image", "label": "the character", "value": "example.png"}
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

