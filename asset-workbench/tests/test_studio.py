from asset_workbench.studio import Studio


def test_state_reports_the_three_stages(tmp_path):
    studio = Studio(tmp_path / "work")
    state = studio.state()

    assert set(state["stages"]) == {"prompts", "generate", "gallery"}
    assert state["stages"]["prompts"]["count"] == 0
    assert state["folder"].endswith("work")


def test_output_root_defaults_under_the_folder(tmp_path):
    studio = Studio(tmp_path / "work")
    assert studio.output_root == tmp_path / "work" / "out"
