"""Ties between catalog characters over HTTP: made and changed, one per ordered pair (a tie both
ways the only one of its pair), never to oneself, in /catalog.json, gone with either character,
removed, and carried by a dump."""

from __future__ import annotations

from conftest import get_json, make_character, post_json


def _relate(wb, **body):
    return post_json(wb.base, "/catalog/relations/save", body)


def _ties(wb):
    return get_json(wb.base, "/catalog.json")["character_relations"]


def test_a_tie_is_made_changed_turned_round_and_removed(workbench):
    matron, mage = (
        make_character(workbench.base, "Ember Matron")["id"],
        make_character(workbench.base, "Fire Mage")["id"],
    )

    status, tie = _relate(
        workbench, from_id=matron, to_id=mage, kind="family", label="mother", note="**fierce**"
    )
    assert status == 200, tie
    assert (tie["from_id"], tie["to_id"], tie["kind"], tie["label"], tie["mutual"]) == (
        matron,
        mage,
        "family",
        "mother",
        False,
    )
    assert _ties(workbench) == [tie]

    # A change keeps what it leaves out; the ends sent swapped turn it round.
    _, changed = _relate(workbench, id=tie["id"], label="mother of")
    assert (changed["kind"], changed["label"], changed["note"]) == (
        "family",
        "mother of",
        "**fierce**",
    )
    _, turned = _relate(workbench, id=tie["id"], from_id=mage, to_id=matron)
    assert (turned["from_id"], turned["to_id"]) == (mage, matron)

    status, removed = post_json(workbench.base, "/catalog/relations/remove", {"id": tie["id"]})
    assert status == 200 and removed == {"removed": tie["id"]}
    assert _ties(workbench) == []


def test_one_tie_per_ordered_pair_and_a_tie_both_ways_holds_its_reverse_too(workbench):
    mage, noble = (
        make_character(workbench.base, "Fire Mage")["id"],
        make_character(workbench.base, "Snow Fox Noble")["id"],
    )
    _, rival = _relate(workbench, from_id=mage, to_id=noble, kind="rival", mutual=True)

    status, same = _relate(workbench, from_id=mage, to_id=noble, kind="friend")
    assert status == 409 and same["code"] == "relation.exists"
    assert same["params"] == {"from_name": "Fire Mage", "to_name": "Snow Fox Noble"}
    status, back = _relate(workbench, from_id=noble, to_id=mage, kind="friend")
    assert status == 409 and back["code"] == "relation.exists"

    # One way, the reverse may have a tie of its own; made both ways again, it may not.
    _relate(workbench, id=rival["id"], mutual=False)
    status, own = _relate(workbench, from_id=noble, to_id=mage, kind="enemy")
    assert status == 200, own
    status, both = _relate(workbench, id=rival["id"], mutual=True)
    assert status == 409 and both["code"] == "relation.exists"
    assert len(_ties(workbench)) == 2


def test_a_tie_turned_round_onto_the_one_back_is_refused_and_changes_neither(workbench):
    mage, noble = (
        make_character(workbench.base, "Fire Mage")["id"],
        make_character(workbench.base, "Snow Fox Noble")["id"],
    )
    _, there = _relate(workbench, from_id=mage, to_id=noble, kind="friend")
    _relate(workbench, from_id=noble, to_id=mage, kind="enemy")
    before = _ties(workbench)

    status, refused = _relate(workbench, id=there["id"], from_id=noble, to_id=mage)

    assert (status, refused["code"]) == (409, "relation.exists"), refused
    assert _ties(workbench) == before


def test_a_tie_refuses_one_end_twice_an_unknown_kind_a_long_label_and_half_a_body(workbench):
    mage = make_character(workbench.base, "Fire Mage")["id"]
    noble = make_character(workbench.base, "Snow Fox Noble")["id"]

    status, refused = _relate(workbench, from_id=mage, to_id=mage, kind="friend")
    assert status == 400 and refused["code"] == "relation.same_ends"
    status, refused = _relate(workbench, from_id=mage, to_id=noble, kind="lover")
    assert status == 400 and refused["code"] == "relation.kind_unknown"
    status, refused = _relate(workbench, from_id=mage, to_id=noble, kind="ally", label="x" * 81)
    assert status == 400 and refused["code"] == "relation.too_long"
    assert refused["params"] == {"what": "the label", "max": 80}
    status, refused = _relate(workbench, from_id=mage, kind="ally")
    assert status == 400 and refused["code"] == "relation.incomplete"
    status, refused = _relate(workbench, from_id=mage, to_id="nobody00", kind="ally")
    assert status == 404 and refused["code"] == "catalog.missing"
    status, refused = post_json(workbench.base, "/catalog/relations/remove", {"id": "nothing0"})
    assert status == 404
    assert _ties(workbench) == []


def test_a_tie_goes_with_either_character_and_is_counted_before(workbench):
    matron, mage = (
        make_character(workbench.base, "Ember Matron")["id"],
        make_character(workbench.base, "Fire Mage")["id"],
    )
    sister = make_character(workbench.base, "Ash Sister")["id"]
    _relate(workbench, from_id=matron, to_id=mage, kind="family", label="mother")
    _relate(workbench, from_id=sister, to_id=mage, kind="family", label="sister", mutual=True)

    removal = get_json(workbench.base, f"/catalog/removal?kind=character&id={mage}")
    assert {"what": "relations", "count": 2} in removal["goes"]

    post_json(workbench.base, "/catalog/characters/remove", {"id": mage})
    assert _ties(workbench) == []
    assert get_json(workbench.base, "/catalog/removal?kind=character&id=" + matron)["goes"][-1] == {
        "what": "relations",
        "count": 0,
    }


def test_a_dump_carries_the_ties_and_a_restore_puts_them_back(workbench):
    matron, mage = (
        make_character(workbench.base, "Ember Matron")["id"],
        make_character(workbench.base, "Fire Mage")["id"],
    )
    _, tie = _relate(workbench, from_id=matron, to_id=mage, kind="mentor", label="taught her")
    dumped = get_json(workbench.base, "/catalog/dump")
    assert [row["id"] for row in dumped["tables"]["character_relations"]] == [tie["id"]]

    post_json(workbench.base, "/catalog/relations/remove", {"id": tie["id"]})
    status, _ = post_json(workbench.base, "/catalog/restore", dumped, headers={"X-Overwrite": "1"})
    assert status == 200
    assert _ties(workbench) == [tie]
