import json

import pytest
from conftest import PNG_1x1, get_bytes, get_json, post_json

from asset_workbench.summary import saved_prompts, summarize


def _render(folder, name):
    run = folder / "renders" / "run-1"
    run.mkdir(parents=True, exist_ok=True)
    (run / name).write_bytes(PNG_1x1)
    return f"renders/run-1/{name}"


def _index(folder, files):
    (folder / ".asset-workbench").mkdir(exist_ok=True)
    entries = [{"id": f"id{i}", "file": f} for i, f in enumerate(files)]
    (folder / ".asset-workbench" / "images.json").write_text(json.dumps(entries), encoding="utf-8")


def test_an_empty_folder_summarizes_to_zero_at_the_first_milestone(tmp_path):
    summary = summarize(tmp_path)
    assert (summary["prompts"], summary["renders"], summary["frames"], summary["sheets"]) == (0, 0, 0, 0)
    assert summary["stage"] == "prompts"
    assert [m["state"] for m in summary["milestones"]] == ["current", "todo", "todo", "todo"]


def test_prompts_and_renders_move_the_stage_on(tmp_path):
    (tmp_path / ".asset-workbench").mkdir(exist_ok=True)
    (tmp_path / ".asset-workbench" / "prompts.json").write_text(json.dumps({"prompts": [{}, {}, {}]}), encoding="utf-8")
    _index(tmp_path, [_render(tmp_path, f"{i}.png") for i in range(6)])
    summary = summarize(tmp_path)
    assert summary["prompts"] == 3
    assert summary["renders"] == 6
    assert summary["previews"] == 4  # a card shows at most four
    assert summary["stage"] == "frames"
    assert [m["state"] for m in summary["milestones"]] == ["done", "done", "current", "todo"]


def test_a_render_whose_file_is_gone_is_not_counted(tmp_path):
    _index(tmp_path, [_render(tmp_path, "a.png"), "renders/run-1/ghost.png"])
    assert summarize(tmp_path)["renders"] == 1


def test_a_broken_index_counts_zero_instead_of_failing(tmp_path):
    (tmp_path / ".asset-workbench").mkdir()
    (tmp_path / ".asset-workbench" / "images.json").write_text("{not json", encoding="utf-8")
    (tmp_path / ".asset-workbench").mkdir(exist_ok=True)
    (tmp_path / ".asset-workbench" / "prompts.json").write_text("[", encoding="utf-8")
    assert summarize(tmp_path)["renders"] == 0


def test_sheets_under_the_output_root_count_as_the_last_milestone(tmp_path):
    out = tmp_path / "elsewhere"
    (out / "sheets").mkdir(parents=True)
    (out / "sheets" / "run.png").write_bytes(PNG_1x1)
    assert summarize(tmp_path, out)["sheets"] == 1


def test_a_project_that_began_as_frames_skips_prompts_and_renders(tmp_path):
    from asset_workbench import frameset

    set_dir = frameset.frames_root(tmp_path) / "walk"
    set_dir.mkdir(parents=True)
    (set_dir / frameset.MANIFEST).write_text(json.dumps({"frames": [{}, {}]}), encoding="utf-8")
    summary = summarize(tmp_path)
    assert summary["frames"] == 2
    assert [m["state"] for m in summary["milestones"]] == ["done", "done", "done", "current"]
    assert summary["stage"] == "sheet"


@pytest.fixture
def listed(workbench):
    """A saved project holding two renders, listed through the real server."""
    folder = workbench.project.parent / "listed"
    folder.mkdir()
    _index(folder, [_render(folder, "a.png"), _render(folder, "b.png")])
    status, entry = post_json(workbench.base, "/projects/add", {"path": str(folder)})
    assert status == 200, entry
    return entry


def test_the_summaries_route_is_keyed_by_project_id(workbench, listed):
    data = get_json(workbench.base, "/projects/summaries.json")
    assert data[listed["id"]]["renders"] == 2
    assert data[listed["id"]]["previews"] == 2


def test_a_preview_is_served_as_a_jpeg_thumbnail(workbench, listed):
    body, content_type = get_bytes(workbench.base, f"/projects/{listed['id']}/preview/0?w=64")
    assert content_type == "image/jpeg"
    assert body[:2] == b"\xff\xd8"


def test_a_preview_past_the_last_one_is_a_404(workbench, listed):
    import urllib.error

    with pytest.raises(urllib.error.HTTPError) as caught:
        get_bytes(workbench.base, f"/projects/{listed['id']}/preview/2")
    assert caught.value.code == 404


def _prompts_file(folder, text):
    (folder / ".asset-workbench").mkdir(exist_ok=True)
    (folder / ".asset-workbench" / "prompts.json").write_text(text, encoding="utf-8")


def test_a_projects_saved_prompts_are_its_labels_and_texts_in_order(tmp_path):
    _prompts_file(tmp_path, json.dumps({"prompts": [
        {"label": "Deer", "prompt": "a deer", "axes": ["pose"]},
        {"prompt": "a fox"},
        {"label": "no text"},
        "junk",
    ]}))
    assert saved_prompts(tmp_path) == [{"label": "Deer", "prompt": "a deer"}, {"label": "", "prompt": "a fox"}]


def test_a_missing_or_broken_prompts_file_reads_as_no_prompts(tmp_path):
    assert saved_prompts(tmp_path) == []
    _prompts_file(tmp_path, "[")
    assert saved_prompts(tmp_path) == []


def test_the_prompts_route_reads_a_project_that_is_not_open(workbench, listed):
    _prompts_file(workbench.project.parent / "listed", json.dumps({"prompts": [{"label": "Deer", "prompt": "a deer"}]}))
    data = get_json(workbench.base, f"/projects/{listed['id']}/prompts.json")
    assert data == {"project": "listed", "count": 1, "prompts": [{"label": "Deer", "prompt": "a deer"}]}


def test_the_prompts_route_for_an_unknown_project_is_a_404(workbench):
    import urllib.error

    with pytest.raises(urllib.error.HTTPError) as caught:
        get_json(workbench.base, "/projects/nobody/prompts.json")
    assert caught.value.code == 404


def test_saving_a_projects_prompts_files_them_under_that_project(workbench, listed):
    status, result = post_json(
        workbench.base, f"/projects/{listed['id']}/prompts/save-to-library",
        {"prompts": [{"prompt": "a deer", "label": "Deer"}]})
    assert status == 200 and len(result["added"]) == 1
    entries = get_json(workbench.base, "/prompt-library.json")["entries"]
    assert [(e["prompt"], e["project"]) for e in entries] == [("a deer", "listed")]


def test_saving_prompts_for_an_unknown_project_is_a_404(workbench):
    status, result = post_json(workbench.base, "/projects/nobody/prompts/save-to-library", {"prompts": []})
    assert status == 404



def test_a_project_opened_on_a_folder_of_frames_counts_them(tmp_path):
    from PIL import Image

    frames = tmp_path / "walk-frames"
    frames.mkdir()
    for n in range(3):
        Image.new("RGB", (4, 4)).save(frames / f"frame_{n}.png")
    project = tmp_path / "project"
    project.mkdir()

    assert summarize(project)["frames"] == 0
    assert summarize(project, None, frames)["frames"] == 3
