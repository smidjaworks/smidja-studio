"""The catalog's own lists over HTTP: animation types made, changed, reordered and removed;
templates, layer presets and asset types removed; a story act's quests reordered. Each refusal
by its code."""

from __future__ import annotations

from conftest import get_json, post_json


def _catalog(workbench) -> dict:
    return get_json(workbench.base, "/catalog.json")


def _anim_types(workbench) -> list[dict]:
    return _catalog(workbench)["anim_types"]


def test_an_animation_type_is_made_changed_and_removed(workbench):
    status, made = post_json(
        workbench.base,
        "/catalog/anim-types/save",
        {"name": "Dash", "category": "movement", "frames": 6, "fps": 12, "loops": True},
    )
    assert status == 200, made
    kept = next(a for a in _anim_types(workbench) if a["id"] == made["id"])
    assert (kept["name"], kept["frames"], kept["fps"], kept["loops"]) == ("Dash", 6, 12, True)
    assert kept["position"] == max(a["position"] for a in _anim_types(workbench))

    status, changed = post_json(
        workbench.base, "/catalog/anim-types/save", {"id": made["id"], "name": "Sprint"}
    )
    assert status == 200 and changed["name"] == "Sprint" and changed["frames"] == 6

    status, removed = post_json(workbench.base, "/catalog/anim-types/remove", {"id": made["id"]})
    assert (status, removed) == (200, {"removed": made["id"]})
    assert made["id"] not in [a["id"] for a in _anim_types(workbench)]


def test_an_animation_type_that_cannot_be_kept_says_why(workbench):
    idle = next(a for a in _anim_types(workbench) if a["name"] == "idle")
    for body, code in (
        ({"name": "  "}, "catalog.no_name"),
        ({"name": "Dash", "category": "sideways"}, "catalog.not_one_of"),
        ({"name": "Dash", "frames": "many"}, "validation.invalid"),
        ({"name": "Dash", "fps": 0}, "catalog.below_one"),
        ({"name": idle["name"]}, "catalog.name_taken"),
    ):
        status, answer = post_json(workbench.base, "/catalog/anim-types/save", body)
        assert (status, answer["code"]) == (400, code), (body, answer)
    for path, body in (
        ("/catalog/anim-types/save", {"id": "nope", "name": "Dash"}),
        ("/catalog/anim-types/remove", {"id": "nope"}),
    ):
        status, answer = post_json(workbench.base, path, body)
        assert (status, answer["code"]) == (404, "catalog.missing"), (path, answer)


def test_the_animation_types_are_reordered_only_all_at_once(workbench):
    ids = [a["id"] for a in _anim_types(workbench)]

    status, answer = post_json(workbench.base, "/catalog/anim-types/reorder", {"ids": ids[::-1]})

    assert (status, answer) == (200, {"ids": ids[::-1]})
    assert [a["id"] for a in _anim_types(workbench)] == ids[::-1]
    status, answer = post_json(workbench.base, "/catalog/anim-types/reorder", {"ids": ids[1:]})
    assert (status, answer["code"]) == (400, "catalog.order_incomplete")
    assert [a["id"] for a in _anim_types(workbench)] == ids[::-1]


def test_a_template_a_layer_preset_and_an_asset_type_are_removed_and_a_missing_one_says_so(
    workbench,
):
    made = {
        "templates": post_json(workbench.base, "/catalog/templates/save", {"name": "Boss"})[1],
        "layer_presets": post_json(workbench.base, "/catalog/layer-presets/save", {"name": "Cave"})[
            1
        ],
        "asset_types": post_json(workbench.base, "/catalog/asset-types/save", {"name": "Junk"})[1],
    }
    paths = {
        "templates": "/catalog/templates/remove",
        "layer_presets": "/catalog/layer-presets/remove",
        "asset_types": "/catalog/asset-types/remove",
    }
    for kind, path in paths.items():
        kept_id = made[kind]["id"]
        assert kept_id in [row["id"] for row in _catalog(workbench)[kind]], kind

        status, answer = post_json(workbench.base, path, {"id": kept_id})

        assert (status, answer) == (200, {"removed": kept_id}), kind
        assert kept_id not in [row["id"] for row in _catalog(workbench)[kind]], kind
        status, answer = post_json(workbench.base, path, {"id": kept_id})
        assert (status, answer["code"]) == (404, "catalog.missing"), (kind, answer)


def _quest(workbench, name):
    status, made = post_json(workbench.base, "/story/quests/save", {"name": name})
    assert status == 200, made
    return made


def test_an_act_s_quests_are_reordered_only_all_at_once(workbench):
    a, b, c = (_quest(workbench, name) for name in "abc")
    act = a["act_id"]

    status, answer = post_json(
        workbench.base, "/story/quests/reorder", {"act_id": act, "ids": [c["id"], a["id"], b["id"]]}
    )

    assert (status, answer) == (200, {"act_id": act, "ids": [c["id"], a["id"], b["id"]]})
    (listed,) = get_json(workbench.base, "/story/overview.json")["acts"]
    assert [q["name"] for q in listed["quests"]] == ["c", "a", "b"]
    for ids in ([a["id"], b["id"]], [a["id"], a["id"], b["id"]]):
        status, answer = post_json(
            workbench.base, "/story/quests/reorder", {"act_id": act, "ids": ids}
        )
        assert (status, answer["code"]) == (400, "catalog.order_incomplete"), ids
    status, answer = post_json(
        workbench.base, "/story/quests/reorder", {"act_id": "nope", "ids": [a["id"]]}
    )
    assert (status, answer["code"]) == (404, "catalog.missing")
