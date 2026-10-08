from asset_workbench.services.registry import Registry
from asset_workbench.studio import Studio


def test_a_folder_opened_from_the_command_line_and_again_from_the_page_shares_one_studio(tmp_path):
    folder = tmp_path / "project"
    folder.mkdir()
    registry = Registry(tmp_path / "projects.json")
    cli = Studio(folder)
    registry.bootstrap(cli)

    entry = registry.add(folder)
    opened = registry.open(entry["id"])

    assert opened is cli
