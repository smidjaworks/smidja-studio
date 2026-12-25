"""scripts/release-sources.py (installer README, Licences): the sources of the setup's GPL parts,
each checked against its pinned SHA-256 and packed into one archive, and that they, the notices
and the licence texts speak of the PyAV the setup installs. Nothing is downloaded here."""

from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Protocol

import pytest

REPO = Path(__file__).resolve().parents[4]
APP = REPO / "apps" / "asset-workbench"


def _load() -> ModuleType:
    path = REPO / "scripts" / "release-sources.py"
    spec = importlib.util.spec_from_file_location("release_sources", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["release_sources"] = module
    spec.loader.exec_module(module)
    return module


sources = _load()


class Source(Protocol):
    url: str
    sha256: str


def _source(tmp_path: Path, name: str, content: bytes, sha256: str = "") -> Source:
    """A source whose address is a file here."""
    origin = tmp_path / "origin" / name
    origin.parent.mkdir(exist_ok=True)
    origin.write_bytes(content)
    pinned = sha256 or hashlib.sha256(content).hexdigest()
    return sources.Source(f"the {name}", name, origin.as_uri(), pinned)


def test_the_archive_holds_every_source_and_says_where_it_came_from(tmp_path: Path):
    a = _source(tmp_path, "a.tar.gz", b"aaa")
    b = _source(tmp_path, "b.tar.xz", b"bbb")
    output = tmp_path / "out" / "sources.zip"
    sources.pack((a, b), tmp_path / "cache", output)
    with zipfile.ZipFile(output) as archive:
        assert archive.namelist() == ["SOURCES.txt", "a.tar.gz", "b.tar.xz"]
        assert archive.read("b.tar.xz") == b"bbb"
        listed = archive.read("SOURCES.txt").decode()
    for source in (a, b):
        assert source.url in listed and source.sha256 in listed
    assert [path.name for path in output.parent.iterdir()] == ["sources.zip"]


def test_the_same_sources_make_the_same_archive(tmp_path: Path):
    a = _source(tmp_path, "a.tar.gz", b"aaa")
    for name in ("one.zip", "two.zip"):
        sources.pack((a,), tmp_path / name[:3], tmp_path / name)
    assert (tmp_path / "one.zip").read_bytes() == (tmp_path / "two.zip").read_bytes()


def test_a_source_that_is_not_the_pinned_one_is_refused_and_not_kept(tmp_path: Path):
    wrong = _source(tmp_path, "a.tar.gz", b"aaa", sha256="0" * 64)
    with pytest.raises(sources.Refused, match="not the pinned"):
        sources.pack((wrong,), tmp_path / "cache", tmp_path / "sources.zip")
    assert not (tmp_path / "sources.zip").exists()
    assert list((tmp_path / "cache").iterdir()) == []


def test_a_source_that_is_gone_is_refused(tmp_path: Path):
    gone = _source(tmp_path, "a.tar.gz", b"aaa")
    (tmp_path / "origin" / "a.tar.gz").unlink()
    with pytest.raises(sources.Refused, match="did not download"):
        sources.pack((gone,), tmp_path / "cache", tmp_path / "sources.zip")


def test_a_kept_download_is_checked_before_it_is_used_again(tmp_path: Path):
    a = _source(tmp_path, "a.tar.gz", b"aaa")
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "a.tar.gz").write_bytes(b"cut off")
    assert sources.fetch(a, cache).read_bytes() == b"aaa"
    (tmp_path / "origin" / "a.tar.gz").unlink()
    assert sources.fetch(a, cache).read_bytes() == b"aaa"


def test_another_pyav_or_python_in_the_setup_is_refused():
    lock = f'\n[[package]]\nname = "av"\nversion = "{sources.PYAV}"\n'
    runtime = f"# the Python\nversion={sources.PYTHON}.9\n"
    sources.check_setup(lock, runtime)
    with pytest.raises(sources.Refused, match="no longer holds PyAV"):
        sources.check_setup(lock.replace(sources.PYAV, "99.0.0"), runtime)
    with pytest.raises(sources.Refused, match="no longer bundles Python"):
        sources.check_setup(lock, "version=3.12.1\n")


def test_the_sources_belong_to_the_pyav_the_setup_installs():
    sources.check_setup(
        (APP / "uv.lock").read_text(encoding="utf-8"),
        (APP / "installer" / "runtime.lock").read_text(encoding="utf-8"),
    )


def test_the_notices_name_the_same_versions_and_every_licence_text():
    notices = (REPO / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    for source in sources.SOURCES:
        version = re.search(r"\d+(?:\.\d+)+", source.file)
        if version:  # x264 has none, only a commit
            assert version[0] in notices, source.what
    texts = {path.name for path in (APP / "installer" / "licenses").glob("*.txt")}
    assert {name for name in texts if f"`{name}`" not in notices} == set()


def test_every_source_is_pinned():
    for source in sources.SOURCES:
        assert source.url.startswith("https://") and re.fullmatch(r"[0-9a-f]{64}", source.sha256)
    files = [source.file for source in sources.SOURCES]
    assert len(set(files)) == len(files)
