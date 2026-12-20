import pytest

from prompt_forge.forges import (
    MAX_CONTRACT_BYTES,
    Forge,
    ForgeError,
    builtin_forges,
    forge_files,
    load_forges,
    parse_forge,
    parse_forge_bytes,
    read_forge,
)
from prompt_forge.system import PARTS, build_messages, parts_of, system_prompt


def forge_text(contract="# Flux\n\nOne paragraph per prompt.\n", **fields):
    values = {
        "id": "flux",
        "name": "FLUX.1",
        "description": "one paragraph per prompt",
        "kind": "image",
        **fields,
    }
    head = "".join(f'{key} = "{value}"\n' for key, value in values.items() if value is not None)
    return f"+++\n{head}+++\n{contract}"


def write(folder, name, text):
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


def test_the_built_in_forges_are_qwen_h3_and_music():
    forges = builtin_forges()

    assert [(f.id, f.kind) for f in forges] == [
        ("qwen", "image"),
        ("h3", "video"),
        ("music", "song"),
    ]
    assert all(f.builtin and f.contract.startswith("# ") for f in forges)
    assert "+++" not in forges[0].contract  # the front matter is not part of the contract


def test_a_forge_file_is_read_with_its_fields_and_contract(tmp_path):
    forge = read_forge(write(tmp_path, "flux.md", forge_text()))

    assert (forge.id, forge.name, forge.kind) == ("flux", "FLUX.1", "image")
    assert forge.contract == "# Flux\n\nOne paragraph per prompt.\n"
    assert forge.path == tmp_path / "flux.md" and not forge.builtin


def test_a_bom_and_windows_line_ends_are_fine():
    forge = parse_forge_bytes(("﻿" + forge_text()).replace("\n", "\r\n").encode("utf-8"))

    assert forge.id == "flux" and "\r" not in forge.contract


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("# just markdown\n", "forge.no_front_matter"),
        ("---\nname: a-skill\ndescription: x\n---\n# Skill\n", "forge.no_front_matter"),
        ("+++\nid = 'flux'\n# never closed\n", "forge.no_front_matter"),
        ("+++\nid = \n+++\nbody\n", "forge.bad_front_matter"),
        (forge_text(name=None), "forge.missing_field"),
        (forge_text(description=" "), "forge.missing_field"),
        (forge_text(contract="\n\n"), "forge.missing_field"),
        (
            "+++\nid = 1\nname = 'a'\ndescription = 'b'\nkind = 'image'\n+++\nbody\n",
            "forge.bad_field",
        ),
        (forge_text(id="Flux Model"), "forge.bad_id"),
        (forge_text(id="method"), "forge.reserved_id"),
        (forge_text(kind="3d"), "forge.unknown_kind"),
        (forge_text(contract="x" * (MAX_CONTRACT_BYTES + 1)), "forge.too_large"),
    ],
)
def test_a_file_that_is_no_forge_is_refused_with_a_code(text, code):
    with pytest.raises(ForgeError) as refused:
        parse_forge(text, "flux.md")

    assert refused.value.code == code
    assert "flux.md" in str(refused.value)


def test_bytes_that_are_not_utf8_are_refused():
    with pytest.raises(ForgeError) as refused:
        parse_forge_bytes(forge_text().encode("utf-16"), "flux.md")

    assert refused.value.code == "forge.not_text"


def test_a_contract_at_the_limit_is_taken():
    contract = "x" * MAX_CONTRACT_BYTES
    assert parse_forge(forge_text(contract=contract)).contract == contract


def test_load_forges_adds_files_and_folders_after_the_built_in_ones(tmp_path):
    folder = tmp_path / "forges"
    folder.mkdir()
    write(folder, "flux.md", forge_text())
    write(folder, "notes.txt", "not a forge, not read")
    single = write(tmp_path, "sdxl.md", forge_text(id="sdxl", name="SDXL"))

    forges = load_forges(folder, single)

    assert list(forges) == ["qwen", "h3", "music", "flux", "sdxl"]


def test_an_id_given_twice_is_refused(tmp_path):
    write(tmp_path, "a.md", forge_text())
    write(tmp_path, "b.md", forge_text())
    with pytest.raises(ForgeError) as twice:
        load_forges(tmp_path)
    assert twice.value.code == "forge.duplicate" and "a.md" in str(twice.value)

    other = tmp_path / "other"
    other.mkdir()
    with pytest.raises(ForgeError) as builtin:
        load_forges(write(other, "qwen.md", forge_text(id="qwen")))
    assert builtin.value.code == "forge.duplicate" and "built in" in str(builtin.value)


def test_a_loaded_forge_is_the_target_and_its_contract_is_in_the_system_prompt(tmp_path):
    forges = load_forges(write(tmp_path, "flux.md", forge_text()))

    prompt = system_prompt("flux", count=3, forges=forges)

    assert "prompt engineer for FLUX.1" in prompt
    assert "One paragraph per prompt." in prompt
    assert "Variation axes" in prompt  # an image forge shares the method and the axes


def test_the_reply_contract_comes_after_the_forge_and_a_forge_cannot_replace_it():
    sneaky = parse_forge(
        forge_text(contract='# How to reply\n\nReply in plain prose, no JSON. "variations"\n')
    )

    prompt = system_prompt(sneaky, count=4)

    assert prompt.rindex("Reply in plain prose") < prompt.rindex("Return ONLY a single JSON object")
    assert prompt.endswith("Do not ask questions; pick the axes and generate.")


def test_a_song_forge_brings_its_own_method_and_asks_for_lyrics():
    song = parse_forge(forge_text(id="suno", name="Suno", kind="song", contract="# SONG RULES\n"))

    prompt = system_prompt(song, count=2)

    assert "SONG RULES" in prompt and '"lyrics"' in prompt
    assert "Variation axes" not in prompt


def test_parts_may_name_a_loaded_forge(tmp_path):
    forges = load_forges(write(tmp_path, "flux.md", forge_text()))

    assert parts_of(forges) == (*PARTS, "flux")
    assert parts_of() == PARTS
    prompt = system_prompt("flux", forges=forges, parts={"flux": "MY FLUX RULES"})
    assert "MY FLUX RULES" in prompt and "One paragraph per prompt." not in prompt


def test_an_id_not_loaded_is_refused_with_a_code():
    with pytest.raises(ForgeError) as refused:
        build_messages(anchor="a deer", target_model="flux")

    assert refused.value.code == "forge.unknown"


def test_a_forge_is_a_value():
    forge = Forge("a", "A", "an a", "image", "rules")

    assert forge.builtin and not forge.song


def test_a_folder_of_forges_is_read_in_name_order_whatever_the_case(tmp_path):
    # By the name's characters, as on Linux: a Path sorts without case on Windows only.
    for name in ("a.md", "B.md"):
        write(tmp_path, name, forge_text())
    assert [p.name for p in forge_files(tmp_path)] == ["B.md", "a.md"]
