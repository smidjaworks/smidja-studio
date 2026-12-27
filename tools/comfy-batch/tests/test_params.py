"""Every value of a workflow can be found and set, whatever the model."""

from pathlib import Path

import pytest

from comfy_batch import (
    auto_map,
    inject,
    load_workflow,
    other_params,
    param_fields,
    text_inputs,
    with_takes,
)
from comfy_batch.workflow import resolve_overrides

SAMPLES = Path(__file__).resolve().parents[3] / "samples" / "workflows"
ACE = SAMPLES / "audio_ace_step_1_5_text_to_song.json"
YUE = SAMPLES / "audio_yue2_text_to_song.json"


def named(graph: dict, info: dict | None = None) -> dict[str, dict]:
    return {p["label"]: p for p in other_params(graph, auto_map(graph), info)}


def without_meta(graph: dict) -> dict:
    """The graph as ComfyUI's own API export says it: no word on what belongs together."""
    return {
        at: {"class_type": n["class_type"], "inputs": dict(n["inputs"])} for at, n in graph.items()
    }


@pytest.mark.parametrize("strip", [False, True])
def test_ace_step_s_tags_are_the_prompt_and_its_seed_is_set_on_both_nodes(strip):
    graph = load_workflow(ACE)
    graph = without_meta(graph) if strip else graph

    patched = inject(graph, auto_map(graph), prompt="doom metal", lyrics="la", seed=7)

    assert patched["94"]["inputs"]["tags"] == "doom metal"
    assert patched["94"]["inputs"]["lyrics"] == "la"
    assert "text" not in patched["94"]["inputs"]
    assert patched["94"]["inputs"]["seed"] == patched["3"]["inputs"]["seed"] == 7


@pytest.mark.parametrize("strip", [False, True])
def test_a_song_s_length_is_set_wherever_it_stands(strip):
    graph = load_workflow(ACE)
    graph = without_meta(graph) if strip else graph

    patch, skipped = resolve_overrides(graph, {"94": {"duration": 60}})

    assert patch == {"94": {"duration": 60}, "98": {"seconds": 60}} and skipped == []


def test_a_value_asked_for_by_itself_is_not_written_over():
    patch, _ = resolve_overrides(
        load_workflow(ACE), {"94": {"duration": 60}, "98": {"seconds": 90}}
    )
    assert patch == {"94": {"duration": 60}, "98": {"seconds": 90}}


def test_a_size_whose_sides_were_saved_as_one_value_is_set_side_by_side():
    side = {"id": "9", "label": "side", "order": 1}
    graph = {
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "a fox"}},
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 768, "height": 768},
            "_meta": {"shared": {"width": side, "height": side}},
        },
        "6": {
            "class_type": "ModelSamplingFlux",
            "inputs": {"width": 768, "height": 768},
            "_meta": {"shared": {"width": side, "height": side}},
        },
        "3": {
            "class_type": "KSampler",
            "inputs": {"seed": 1, "positive": ["2", 0], "latent_image": ["5", 0]},
        },
    }
    patched = inject(graph, auto_map(graph), prompt="a fox", seed=1, width=1344, height=768)
    for node in ("5", "6"):
        assert patched[node]["inputs"] == {"width": 1344, "height": 768}


def test_equal_numbers_that_are_no_seed_and_no_length_stay_apart():
    graph = without_meta(load_workflow(ACE))
    patch, _ = resolve_overrides(graph, {"3": {"cfg": 4}})  # denoise and batch_size are 1 too
    assert patch == {"3": {"cfg": 4}}


@pytest.mark.parametrize("strip", [False, True])
def test_yue2_s_texts_are_set_on_the_nodes_they_are_wired_from(strip):
    graph = load_workflow(YUE)
    graph = without_meta(graph) if strip else graph
    node_map = auto_map(graph)

    patched = inject(graph, node_map, prompt="sea shanty", lyrics="heave", seed=7)

    assert node_map.lyrics_at == "33:37"
    assert patched["33:36"]["inputs"] == {"value": "sea shanty"}
    assert patched["33:37"]["inputs"] == {"value": "heave"}
    assert patched["33:34"]["inputs"] == {"seed": 7}


def test_what_the_author_put_forward_comes_first_under_its_name():
    graph = load_workflow(YUE)
    params = other_params(graph, auto_map(graph))

    # Style, Lyrics and seed are set by the render itself.
    assert [p["label"] for p in params if p["group"] == "author"] == [
        "mode",
        "ABC_planning",
        "max_duration",
        "ckpt_name",
    ]
    assert params[0]["also"] == [{"node": "33:25", "widget": "mode"}]
    assert [p["group"] for p in params] == sorted(p["group"] for p in params)


@pytest.mark.parametrize("path", sorted(SAMPLES.glob("[!t]*.json")), ids=lambda p: p.stem)
def test_every_value_of_a_workflow_is_offered_or_set_by_the_render(path):
    graph = load_workflow(path)
    node_map = auto_map(graph)
    offered = other_params(graph, node_map)
    places = {(p["node"], p["widget"]) for p in offered}
    places |= {(t["node"], t["widget"]) for p in offered for t in p["also"]}
    places |= {(f["node"], f["widget"]) for f in param_fields(graph, node_map)}

    before = {(n, w): v for n, node in graph.items() for w, v in node["inputs"].items()}
    after = inject(graph, node_map, prompt="\0", seed=-1, lyrics="\0", width=-1, height=-1)
    own = {at for at, v in before.items() if after[at[0]]["inputs"][at[1]] != v}
    left = {at for at, v in before.items() if isinstance(v, (str, int, float))} - places - own
    # A picture has its own slot, and a choice that brings inputs along cannot be changed alone.
    assert {w for _, w in left} <= {"image", "format", "sampling_mode"}
    assert not own & places


INFO = {
    "TextEncodeAceStepAudio1.5": {
        "input": {
            "required": {
                "bpm": ["INT", {"min": 10, "max": 300, "tooltip": "Beats per minute"}],
                "keyscale": ["COMBO", {"options": ["C major", "E minor"]}],
                "timesignature": [["2", "3", "4"], {}],
                "cfg_scale": ["FLOAT", {"min": 0.0, "max": 100.0, "step": 0.1, "advanced": True}],
            }
        }
    }
}


def test_the_node_info_gives_a_field_its_kind_its_choices_and_its_range():
    fields = named(load_workflow(ACE), INFO)

    assert (fields["bpm"]["min"], fields["bpm"]["max"]) == (10, 300)
    assert fields["bpm"]["hint"] == "Beats per minute"
    assert (fields["keyscale"]["kind"], fields["keyscale"]["options"]) == (
        "enum",
        ["C major", "E minor"],
    )
    assert fields["timesignature"]["options"] == ["2", "3", "4"]
    # Saved as a whole number, it still takes a fraction.
    assert (fields["cfg_scale"]["kind"], fields["cfg_scale"]["advanced"]) == ("float", True)


def test_an_input_a_choice_brought_is_described_by_that_choice():
    graph = load_workflow(SAMPLES / "image_qwen_image_2_1_edit.json")
    top_k = ["INT", {"min": 0, "max": 1000}]
    choice = {"key": "on", "inputs": {"required": {"top_k": top_k}}}
    graph["459:500"]["inputs"]["sampling_mode"] = "on"
    info = {
        "TextGenerate": {
            "input": {
                "required": {"sampling_mode": ["COMFY_DYNAMICCOMBO_V3", {"options": [choice]}]}
            }
        }
    }
    assert named(graph, info)["sampling_mode.top_k"]["max"] == 1000


def test_a_choice_that_may_bring_inputs_is_not_offered_even_where_the_saved_one_brought_none():
    choices = [
        {"key": "flac", "inputs": {}},
        {"key": "mp3", "inputs": {"required": {"quality": ["COMBO", {"options": ["V0"]}]}}},
    ]
    spec = {"format": ["COMFY_DYNAMICCOMBO_V3", {"options": choices}]}
    info = {"SaveAudioAdvanced": {"input": {"required": spec}}}
    graph = load_workflow(ACE)
    assert graph["106"]["inputs"]["format"] == "flac"
    assert "format" not in named(graph, info)


def test_the_sampler_s_choices_are_read_in_the_newer_spelling_too():
    graph = load_workflow(ACE)
    info = {
        "KSampler": {
            "input": {"required": {"sampler_name": ["COMBO", {"options": ["euler", "heun"]}]}}
        }
    }
    (field,) = param_fields(graph, auto_map(graph), info)
    assert (field["kind"], field["options"]) == ("enum", ["euler", "heun"])


def test_a_text_is_pinned_to_an_input_by_name():
    graph = load_workflow(ACE)
    node_map = auto_map(graph, {"positive": "94.lyrics", "lyrics": "94.tags"})
    assert (node_map.positive, node_map.positive_widget) == ("94", "lyrics")
    assert (node_map.lyrics_at, node_map.lyrics_widget) == ("94", "tags")


@pytest.mark.parametrize("pin", ["3", "94.text", "999"])
def test_a_pin_with_nothing_to_set_is_refused_rather_than_added(pin):
    with pytest.raises(ValueError, match=f"positive={pin}"):
        auto_map(load_workflow(ACE), {"positive": pin})


def test_a_graph_says_itself_where_its_words_go_and_a_pin_wins_over_it():
    graph = load_workflow(ACE)
    marked = with_takes(graph, {"prompt": "94.lyrics", "lyrics": "94.tags"})

    said = auto_map(marked)
    assert (said.positive_widget, said.lyrics_widget) == ("lyrics", "tags")
    assert auto_map(marked, {"positive": "94.tags"}).positive_widget == "tags"
    assert auto_map(graph).positive_widget == "tags"  # the graph handed in is as it was
    # What the file no longer has, or never held as words, is not said.
    assert with_takes(graph, {"prompt": "7.text", "lyrics": "94.bpm"}) == graph


@pytest.mark.parametrize("source", [ACE, YUE], ids=["ace", "yue"])
def test_the_inputs_that_hold_words_have_the_prompt_s_and_the_lyrics_and_no_file(source):
    graph = load_workflow(source)
    node_map = auto_map(graph)
    found = {(p["node"], p["widget"]) for p in text_inputs(graph)}

    assert (node_map.positive, node_map.positive_widget) in found
    assert (node_map.lyrics_at, node_map.lyrics_widget) in found
    assert not {widget for _, widget in found} & {"ckpt_name", "sampler_name", "filename_prefix"}
