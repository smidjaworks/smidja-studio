"""The models the app knows by licence (model_licences.json): what a pipeline's model files are,
which model each is, and what its licence lets a studio in the EU or elsewhere do."""

from __future__ import annotations

import pytest

from asset_workbench import model_licences
from asset_workbench.services.comfy_service import STARTER_DIR
from comfy_batch import load_workflow


def _starter(name: str) -> dict:
    return load_workflow(STARTER_DIR / name)  # an API export, or a plain save


@pytest.mark.parametrize(
    ("starter", "eu", "elsewhere"),
    [
        ("image_qwen_image_2_1_edit.json", "not_commercial", "not_commercial"),
        ("video_minimax_h3_image_to_video.json", "not_here", "condition"),
        ("audio_minimax_music_3_text_to_song.json", "condition", "condition"),
        ("audio_ace_step_1_5_text_to_song.json", "ok", "ok"),
        ("audio_yue2_text_to_song.json", "condition", "condition"),
        ("describe-qwen3vl.json", "ok", "ok"),
    ],
)
def test_each_starter_has_its_licences_verdict_for_the_eu_and_elsewhere(starter, eu, elsewhere):
    graph = _starter(starter)

    assert model_licences.of_graph(graph, "eu")["verdict"] == eu
    assert model_licences.of_graph(graph, "elsewhere")["verdict"] == elsewhere


def test_every_model_file_of_a_starter_is_one_the_list_knows():
    for path in sorted(STARTER_DIR.glob("*.json")):
        uses = model_licences.of_graph(_starter(path.name), "eu")
        assert all(use["model"] for use in uses["models"]), (path.name, uses["models"])


def test_the_more_particular_model_wins_over_a_broader_one():
    assert (
        model_licences.known("qwen_image_2.1_int8_convrot.safetensors")["name"] == "Qwen-Image 2.1"
    )
    assert model_licences.known("qwen_image_2512_fp8.safetensors")["name"] == "Qwen-Image 2512"
    assert model_licences.known("qwen_image_vae.safetensors")["name"] == "Qwen-Image"
    # A text encoder made for H3 is H3's, though it is a Qwen3-VL.
    assert model_licences.known("qwen3vl_32b_minimax_h3_nvfp4.safetensors")["name"] == "MiniMax H3"


def test_a_file_no_model_matches_is_not_known_and_makes_the_pipeline_not_known():
    graph = {
        "1": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": "my_mix_v3.safetensors"},
        },
        "2": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        "3": {"class_type": "KSampler", "inputs": {"sampler_name": "euler", "model": ["1", 0]}},
    }

    found = model_licences.of_graph(graph, "eu")

    assert [u["file"] for u in found["models"]] == [
        "my_mix_v3.safetensors",
        "qwen_image_vae.safetensors",
    ]
    assert found["models"][0] == {
        "file": "my_mix_v3.safetensors",
        "model": None,
        "licence": None,
        "verdict": "unknown",
    }
    assert found["verdict"] == "unknown"


def test_a_model_in_a_subfolder_is_named_by_its_file_and_a_credit_is_carried():
    graph = {
        "1": {
            "class_type": "Loader",
            "inputs": {"name": "music\\minimax_music3_dit_fp16.safetensors"},
        }
    }

    (use,) = model_licences.of_graph(graph, "eu")["models"]

    assert use["file"] == "minimax_music3_dit_fp16.safetensors"
    assert use["credit"] == "MiniMax-Music3" and use["verdict"] == "condition"


def test_every_model_names_a_licence_the_list_has():
    table = model_licences.table()
    assert all(m["licence"] in table["licences"] for m in table["models"])
    assert all(
        lic["verdict"] in ("ok", "condition", "not_commercial")
        for lic in table["licences"].values()
    )


def test_every_model_has_a_page_a_use_and_a_support_and_every_licence_text_a_link():
    table = model_licences.table()
    for model in table["models"]:
        assert model["page"].startswith("https://"), model["name"]
        assert model["used_for"] and model["support"] in ("starter", "works"), model["name"]
        licence = table["licences"][model["licence"]]
        assert (model.get("licence_url") or licence.get("url", "")).startswith("https://"), model


def test_the_supported_models_are_exactly_the_ones_a_starter_runs():
    """A starter is claimed by the model it is for, and a model claims only starters there are:
    "supported" stays true when a starter is added or removed."""
    shipped = {path.name for path in STARTER_DIR.glob("*.json")}
    claimed = [s for m in model_licences.table()["models"] for s in m.get("starters", [])]

    assert sorted(claimed) == sorted(shipped)
    for model in model_licences.table()["models"]:
        assert (model["support"] == "starter") == bool(model.get("starters")), model["name"]


def test_every_starter_is_credited_to_the_template_it_came_from():
    credits = (STARTER_DIR / "README.md").read_text(encoding="utf-8")
    for path in STARTER_DIR.glob("*.json"):
        row = next(line for line in credits.splitlines() if line.startswith(f"| `{path.name}`"))
        assert "https://github.com/Comfy-Org/workflow_templates/blob/" in row, path.name


def test_the_list_puts_the_supported_models_first_with_their_verdict_for_the_region():
    rows = model_licences.rows("eu")
    supported = [r["name"] for r in rows if r["support"] == "starter"]

    assert [r["name"] for r in rows[: len(supported)]] == supported
    assert supported == [
        "ACE-Step 1.5",
        "MiniMax H3",
        "MiniMax Music 3",
        "Qwen-Image 2.1",
        "Qwen3-VL",
        "YuE2",
    ]
    by_name = {r["name"]: r for r in rows}
    h3 = by_name["MiniMax H3"]
    assert h3["verdict"] == "not_here" and h3["credit"] == "MiniMax H3"
    assert "from_press" not in h3 and by_name["Qwen-Image 2.1"]["from_press"]
    elsewhere = {r["name"]: r for r in model_licences.rows("elsewhere")}
    assert elsewhere["MiniMax H3"]["verdict"] == "condition"
    assert by_name["MiniMax Music 3"]["credit"] == "MiniMax-Music3"


def test_krea_2_is_free_with_a_condition_under_a_million_a_year():
    krea = model_licences.known("krea2_turbo_fp8.safetensors")
    row = model_licences.row_of(krea, "eu")

    assert row["verdict"] == "condition" and "US$1M" in row["terms"]
    assert row["url"] == "https://krea.ai/krea-2-licensing"
