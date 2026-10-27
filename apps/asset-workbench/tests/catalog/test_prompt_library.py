"""The prompt library keeps a song's lyrics with its caption."""

from __future__ import annotations

from conftest import get_json, post_json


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
