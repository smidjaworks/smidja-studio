"""Helpers the test modules share."""

import pytest
from PIL import Image

from background_remover.cli import main


@pytest.fixture
def cli(tmp_path, capsys):
    """Run the CLI in process on one saved image and hand back (code, stderr).

    ``image`` is saved as ``a.png`` in ``tmp_path`` (a dark square on white when
    left out); ``argv`` follows the input path on the command line.
    """

    def run(*argv, image=None):
        if image is None:
            image = Image.new("RGBA", (32, 32), (255, 255, 255, 255))
            image.paste((10, 20, 30, 255), (8, 8, 24, 24))
        image.save(tmp_path / "a.png")
        code = main([str(tmp_path / "a.png"), *argv])
        return code, capsys.readouterr().err

    return run
