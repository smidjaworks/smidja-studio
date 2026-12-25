"""The prompt library keeps a song's lyrics with its caption."""

from __future__ import annotations

from conftest import get_json, post_json
from sqlmodel import select

from asset_workbench.catalog.db import SavedPrompt
from asset_workbench.catalog.repository import LibraryRepository, PromptRepository
from asset_workbench.services.catalog_database import CatalogDatabase


def test_a_song_s_lyrics_are_saved_with_it_and_an_older_save_takes_them(workbench):
    post_json(workbench.base, "/prompt-library/add", {"prompts": [{"prompt": "a harp lullaby"}]})
    status, data = post_json(
        workbench.base,
        "/prompt-library/add",
        {
            "prompts": [
                {"prompt": "a harp lullaby", "lyrics": "[verse]\nsleep now"},
                {"prompt": "a boss theme", "lyrics": "[intro]\n[outro]"},
            ]
        },
    )

    assert status == 200, data
    saved = {
        e["prompt"]: e.get("lyrics")
        for e in get_json(workbench.base, "/prompt-library.json")["entries"]
    }
    assert saved["a harp lullaby"] == "[verse]\nsleep now"
    assert saved["a boss theme"] == "[intro]\n[outro]"


def test_a_prompt_without_lyrics_has_none_in_the_library(workbench):
    post_json(workbench.base, "/prompt-library/add", {"prompts": [{"prompt": "a red fox"}]})

    (entry,) = get_json(workbench.base, "/prompt-library.json")["entries"]
    assert "lyrics" not in entry


def test_a_search_finds_capitals_outside_ascii_and_the_prompts_own_picture(tmp_path):
    db = CatalogDatabase(tmp_path / "catalog.sqlite3")
    try:
        with db.writing() as session:
            repo = PromptRepository(session)
            repo.add([{"prompt": "Šedý vlk"}, {"prompt": "a red fox"}], project="Říše")
            repo.add([{"prompt": "a deer"}], project="Forest")
            fox = session.exec(select(SavedPrompt).where(SavedPrompt.prompt == "a red fox")).one()
            fox.label = "Černý"
            LibraryRepository(session).add([{"id": "w1", "file": "/w.png", "prompt": "Šedý vlk"}])

            def found(text):
                entries = repo.search(text)["entries"]
                return sorted(e["prompt"] for e in entries)

            assert found("project:Říše") == found("říše") == ["a red fox", "Šedý vlk"]
            assert found("-project:říše") == ["a deer"]
            assert found("label:Černý") == found("ČERNÝ") == ["a red fox"]
            (wolf,) = repo.search("Šedý")["entries"]
            assert wolf["render"] == "w1"
    finally:
        db.close()
