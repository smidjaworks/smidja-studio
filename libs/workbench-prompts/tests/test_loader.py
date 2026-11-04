"""Reading prompt files: the front matter, the body, the names, and what a file may not say."""

from __future__ import annotations

from pathlib import Path

import pytest

from workbench_prompts import BadRegistry, Registry, Var, load_directory, parse

HERE = Path(__file__).parent / "prompts"


def front(body: str = "Hi.", **extra: str) -> str:
    lines = ['id = "a"', 'kind = "system"', 'target = "writer"', 'title = "a"', *extra.values()]
    return "+++\n" + "\n".join(lines) + "\n+++\n" + body + "\n"


def test_a_directory_is_read_in_path_order_and_its_readme_skipped():
    keys = [spec.key for spec in load_directory(HERE)]
    assert keys == ["contract", "greet.hello", "greet.hello@terse", "greet.tags"]


def test_the_front_matter_and_the_body():
    spec = parse((HERE / "greet" / "greet.hello.md").read_text(encoding="utf-8"), "x.md")
    assert (spec.id, spec.kind, spec.target, spec.title) == (
        "greet.hello",
        "system",
        "writer",
        "say hello",
    )
    assert spec.hint == "what the model is told first" and spec.editable is True
    assert spec.vars == (Var("name", "str", "Ana"), Var("count", "int", 3))
    assert spec.body == 'Hello $name, here are $count notes. Answer as {"notes": []}; it costs $$0.'


def test_exactly_one_trailing_newline_is_taken_off():
    assert parse(front("two lines\n"), "x.md").body == "two lines\n"
    assert parse(front(""), "x.md").body == ""
    assert parse("+++\n" + front()[4:].removesuffix("\n"), "x.md").body == "Hi."


def test_a_list_variable_keeps_its_separator_and_a_tuple_sample():
    spec = load_directory(HERE)[-1]
    assert spec.vars[0] == Var("tags", "list", ("red", "small"), True, ", ")
    assert spec.vars[1].required is False


def test_a_variant_comes_from_the_file_name():
    specs = {spec.key: spec for spec in load_directory(HERE)}
    assert specs["greet.hello@terse"].id == "greet.hello"
    assert specs["greet.hello@terse"].variant == "terse"


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("no front matter", "starts with a \\+\\+\\+ line"),
        ("+++\nid = 'a'\n", "no closing"),
        (front(x="id = = 1"), "not TOML"),
        (front(x='colour = "red"'), "does not know: colour"),
        ("+++\nid = 'a'\nkind = 'k'\ntarget = 't'\n+++\nbody", "title must be text"),
        (front(x="editable = 'no'"), "editable is true or false"),
        (front(x="[vars.n]\ntype = 'float'\nsample = 1.0"), "type is one of"),
        (front(x="[vars.n]\ntype = 'str'"), "needs a sample"),
        (front(x="[vars.n]\ntype = 'list'\nsample = []"), "separator"),
        (front(x="[vars.n]\ntype = 'str'\nsample = ''\nseparator = ','"), "only a list"),
        (front(x="[vars.variant]\ntype = 'str'\nsample = ''"), "not a name"),
        (front(x="[vars.n]\ntype = 'str'\nsample = ''\nwhat = 1"), "does not know: what"),
    ],
)
def test_a_file_that_is_wrong_says_where_and_what(text, says):
    with pytest.raises(BadRegistry, match=says) as caught:
        parse(text, "wrong.md")
    assert "wrong.md" in str(caught.value)


def test_a_file_is_named_after_its_id(tmp_path):
    (tmp_path / "b.md").write_text(front(), encoding="utf-8")
    with pytest.raises(BadRegistry, match=r"the file of 'a' is a\.md"):
        load_directory(tmp_path)


def test_a_folder_that_is_not_there_is_refused(tmp_path):
    with pytest.raises(BadRegistry, match="not a folder"):
        load_directory(tmp_path / "nowhere")


def test_a_package_is_read_through_its_resources(tmp_path, monkeypatch):
    package = tmp_path / "host_prompts"
    (package / "group").mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "group" / "a.md").write_text(front("from a package"), encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    registry = Registry.from_package("host_prompts")
    assert registry.ids() == ["a"] and registry.render("a") == "from a package"
    assert registry.get("a").source == "host_prompts/group/a.md"


def test_crlf_files_read_as_lf(tmp_path):
    (tmp_path / "a.md").write_bytes(front("one\ntwo").replace("\n", "\r\n").encode())
    assert Registry.from_directory(tmp_path).render("a") == "one\ntwo"
