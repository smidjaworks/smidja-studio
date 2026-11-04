"""The engines the exports write for are export adapters; the page's API and the pack stage agree."""

from __future__ import annotations

from pathlib import Path

import yaml

from asset_workbench.exports.engines import ENGINES, sheet_engines, sheet_suffixes
from asset_workbench.exports.level import level_engines
from sprite_packer import ENGINES as PACKED

SCHEMAS = Path(__file__).resolve().parents[4] / "schemas/workbench-api/schema/components/schemas"


def test_a_game_export_writes_for_each_engine_or_none():
    assert sheet_engines() == ("godot", "unity", "plain")


def test_the_pack_stage_can_write_every_engine_offered():
    assert set(ENGINES.names("sheet")) <= set(PACKED)


def test_the_api_offers_the_same_engines():
    def engines(file: str, body: str) -> tuple[str, ...]:
        schema = yaml.safe_load((SCHEMAS / file).read_text(encoding="utf-8"))
        return tuple(schema[body]["properties"]["engine"]["enum"])

    assert engines("catalog.yaml", "GameExportBody") == sheet_engines()
    assert engines("levels.yaml", "LevelWriteBody") == level_engines() == ("godot",)


def test_a_sheet_s_files_end_as_its_engine_names_them():
    assert sheet_suffixes("godot", "knight/walk_down") == [".png", ".json", ".tres"]
    assert sheet_suffixes("unity", "knight/walk_down") == [".png", ".json", ".png.meta"]
    assert sheet_suffixes("plain", "fox") == [".png", ".json"]
