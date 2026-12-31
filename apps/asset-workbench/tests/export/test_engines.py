"""The engines the exports write for are export adapters; the page's API and the pack stage agree."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from conftest import get_json

from asset_workbench.features.catalog.exports.engines import ENGINES, sheet_engines, sheet_suffixes
from sprite_packer import ENGINES as PACKED

SCHEMAS = Path(__file__).resolve().parents[4] / "schemas/workbench-api/schema/components/schemas"


def test_a_game_export_writes_for_each_engine_or_none():
    assert sheet_engines() == ("godot", "unity", "plain")


def test_the_pack_stage_can_write_every_engine_offered():
    assert set(ENGINES.names("sheet")) <= set(PACKED)


def test_the_api_offers_the_same_engines():
    schema = yaml.safe_load((SCHEMAS / "catalog.yaml").read_text(encoding="utf-8"))
    engine = schema["GameExportBody"]["properties"]["engine"]
    refs = [one.get("$ref", "") for one in engine.get("oneOf", [engine])]
    named = [schema[ref[2:]]["enum"] for ref in refs if ref.startswith("#/")]
    inline = [one["enum"] for one in engine.get("oneOf", [engine]) if "enum" in one]
    assert [tuple(names) for names in (*named, *inline)] == [sheet_engines()]


def test_a_sheet_s_files_end_as_its_engine_names_them():
    assert sheet_suffixes("godot", "knight/walk_down") == [".png", ".json", ".tres"]
    assert sheet_suffixes("unity", "knight/walk_down") == [".png", ".json", ".png.meta"]
    assert sheet_suffixes("plain", "fox") == [".png", ".json"]


def test_the_game_export_is_offered_the_sheet_engines_and_adds_plain(workbench):
    listed = get_json(workbench.base, "/catalog/export/game/engines.json")
    assert (*[e["name"] for e in listed], "plain") == sheet_engines()
    assert [e["label"] for e in listed] == ["Godot", "Unity"]


@pytest.mark.page
def test_the_pack_dialog_offers_what_sprite_packer_writes():
    # pack_model.ts keeps its own list (the dialog draws before any answer); it may not drift.
    pack_model = (
        Path(__file__).resolve().parents[2]
        / "src/asset_workbench/ui/static/stages/build/pack/pack_model.ts"
    ).read_text(encoding="utf-8")
    body = pack_model[pack_model.index("export const ENGINES") :].split("];", 1)[0]
    assert tuple(re.findall(r'^  \["([a-z]+)", ', body, re.M)) == tuple(PACKED)
