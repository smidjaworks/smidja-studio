#!/usr/bin/env python3
"""Pack the sources of the GPL parts of the Windows setup, to go beside it on the release.

    python scripts/release-sources.py --output <file>.zip      # download, check, pack
    python scripts/release-sources.py --output <file>.zip --cache <folder>

The setup carries PyAV's wheel, whose FFmpeg is linked to x264 and x265 (GPL). Whoever hands those
out hands out the source too, from the same place, for as long as the setup is there (ADR 0012), so
`scripts/release.py` runs this and attaches what it writes; a release stops without it.

Every library in the wheel's `av.libs` is in the archive, exactly as it was built: what
pyav-ffmpeg's `scripts/pkg.py` names, its patches, and the MSYS2 packages of the compiler's own
libraries. Each file is pinned by its SHA-256; one that differs, or is gone, stops the run. When
PyAV is raised this refuses until SOURCES and THIRD_PARTY_NOTICES.md follow it (installer README,
Licences). It publishes nothing. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "apps" / "asset-workbench"
CACHE = APP / "installer" / "build" / "cache" / "sources"
CHUNK = 1024 * 1024
TIMEOUT_S = 60
# A zip says when each file was written; one fixed day makes the same sources the same archive.
STAMP = (1980, 1, 1, 0, 0, 0)

# The PyAV these are the sources of, and the Python whose wheel the setup installs: uv.lock holds
# another PyAV for a newer Python.
PYAV = "18.1.1"
PYTHON = "3.11"


class Refused(Exception):
    """Sources that cannot be packed, and the sentence that says why."""


class Source(NamedTuple):
    what: str
    file: str
    url: str
    sha256: str


MSYS2 = "https://repo.msys2.org/mingw/sources"
SOURCES = (
    Source(
        f"PyAV {PYAV}",
        "av-18.1.1.tar.gz",
        "https://files.pythonhosted.org/packages/d8/d0/879cbd987c085e3c0d45e1bb2e30445f8f5d9265603e3580c71c28687002/av-18.1.1.tar.gz",
        "2e364c39521e10a1599c3cffad3f1039999fe727f56bd8545746beb311a060a2",
    ),
    Source(
        "the scripts and patches the libraries are built with (pyav-ffmpeg 8.1.3-1)",
        "pyav-ffmpeg-8.1.3-1.tar.gz",
        "https://github.com/PyAV-Org/pyav-ffmpeg/archive/11aa2e28d0f07657da5f7256ba59e1e9214f9009.tar.gz",
        "506c64f590d9cb8a6e685bd4564ac21bbc2ba346c3abeef72a009dd1bb1b6b5f",
    ),
    Source(
        "FFmpeg 8.1.3",
        "ffmpeg-8.1.3.tar.xz",
        "https://ffmpeg.org/releases/ffmpeg-8.1.3.tar.xz",
        "7138d28c96d9d3e3af4ee3d8cad72741f8ffb40da90c1112235dea3ecd3178a3",
    ),
    Source(
        "x264, core 165",
        "x264-b35605ace3ddf7c1a5d67a2eb553f034aef41d55.tar.bz2",
        "https://code.videolan.org/videolan/x264/-/archive/b35605ace3ddf7c1a5d67a2eb553f034aef41d55/x264-b35605ace3ddf7c1a5d67a2eb553f034aef41d55.tar.bz2",
        "6eeb82934e69fd51e043bd8c5b0d152839638d1ce7aa4eea65a3fedcf83ff224",
    ),
    Source(
        "x265 4.3",
        "x265_4.3.tar.gz",
        "https://github.com/Multicorewareinc/x265/releases/download/4.3/x265_4.3.tar.gz",
        "83c53e4c8bbb8f1e33ed59e10a7d621d1d7801ca853910c3eb41f038b8ffb121",
    ),
    Source(
        "LAME, as bwlame 4.1.0",
        "bwlame-4.1.0.tar.gz",
        "https://github.com/basswood-io/bwlame/archive/refs/tags/v4.1.0.tar.gz",
        "f07647a8db7cf511cb6a82e69483bc3c1ad87355995a74193801029c368cb45c",
    ),
    Source(
        "Opus 1.6.1",
        "opus-1.6.1.tar.gz",
        "https://ftp.osuosl.org/pub/xiph/releases/opus/opus-1.6.1.tar.gz",
        "6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1",
    ),
    Source(
        "dav1d 1.5.4",
        "dav1d-1.5.4.tar.bz2",
        "https://code.videolan.org/videolan/dav1d/-/archive/1.5.4/dav1d-1.5.4.tar.bz2",
        "2abfb0c89212e6e4733a54e0ae509ec00a5b845a6360946f918806e14aedb011",
    ),
    Source(
        "SVT-AV1 4.3.0",
        "SVT-AV1-v4.3.0.tar.bz2",
        "https://gitlab.com/AOMediaCodec/SVT-AV1/-/archive/v4.3.0/SVT-AV1-v4.3.0.tar.bz2",
        "9223ce06e6172ad41357ed23b3b00f036e03794b86b0e20ea9ccb3f648b8955d",
    ),
    Source(
        "libvpx 1.17.0",
        "libvpx-1.17.0.tar.gz",
        "https://github.com/webmproject/libvpx/archive/refs/tags/v1.17.0.tar.gz",
        "1020f184046187baa2985dbde38e0691f49c44088bca7a1842b0236c6081dc0a",
    ),
    Source(
        "libwebp 1.6.0",
        "libwebp-1.6.0.tar.gz",
        "https://github.com/webmproject/libwebp/archive/refs/tags/v1.6.0.tar.gz",
        "93a852c2b3efafee3723efd4636de855b46f9fe1efddd607e1f42f60fc8f2136",
    ),
    Source(
        "libvmaf 3.2.1",
        "vmaf-3.2.1.tar.gz",
        "https://github.com/Netflix/vmaf/archive/refs/tags/v3.2.1.tar.gz",
        "5df7386911bc15fd1ca783132528748d219768ae4fc5f8e0b61184f041648092",
    ),
    Source(
        "libvpl 2.17.0",
        "libvpl-2.17.0.tar.gz",
        "https://github.com/intel/libvpl/archive/refs/tags/v2.17.0.tar.gz",
        "4de3e2faf1e8307fb282e4a43f443191810f6a6b0a484fffa7995ba1c814c6ec",
    ),
    Source(
        "nv-codec-headers 13.0.19.1",
        "nv-codec-headers-n13.0.19.1.tar.gz",
        "https://github.com/FFmpeg/nv-codec-headers/archive/refs/tags/n13.0.19.1.tar.gz",
        "c293161bd92dac53f2f8fab08abcd4f96773c3644a57b23c2260b4be2311ab2f",
    ),
    Source(
        "AMF headers 1.5.3",
        "AMF-headers-v1.5.3.tar.gz",
        "https://github.com/GPUOpen-LibrariesAndSDKs/AMF/releases/download/v1.5.3/AMF-headers-v1.5.3.tar.gz",
        "0f521ad98041f8001147cded4a660127f18b1c27a801a5cd691bda1fa48381be",
    ),
    Source(
        "libiconv 1.19, with MSYS2's patches",
        "mingw-w64-libiconv-1.19-1.src.tar.zst",
        f"{MSYS2}/mingw-w64-libiconv-1.19-1.src.tar.zst",
        "74428280c17094da5b702c29b2e1a0abae59556ea5dfdd65705cc8ccc1e000fb",
    ),
    Source(
        "zlib 1.3.2, with MSYS2's patches",
        "mingw-w64-zlib-1.3.2-2.src.tar.zst",
        f"{MSYS2}/mingw-w64-zlib-1.3.2-2.src.tar.zst",
        "eef69dea52357e01b272d6fd6dc4d7c0773f71260cb7bcde6047c8c383518db3",
    ),
    Source(
        "winpthreads of mingw-w64 14, with MSYS2's patches",
        "mingw-w64-winpthreads-14.0.0.r426.g4564ee4b5-1.src.tar.zst",
        f"{MSYS2}/mingw-w64-winpthreads-14.0.0.r426.g4564ee4b5-1.src.tar.zst",
        "5493832de1b7e24f09edb556ed409091b0844f9677212c4865618d6f93c508be",
    ),
    Source(
        "the GCC 16.2.0 runtime libraries, with MSYS2's patches",
        "mingw-w64-gcc-16.2.0-4.src.tar.zst",
        f"{MSYS2}/mingw-w64-gcc-16.2.0-4.src.tar.zst",
        "a1792a44764405bc365746e0e60f0daa122076cec0dddd35a781d141f94273cf",
    ),
)


def say(line: str) -> None:
    print(f"-- {line}", flush=True)


def check_setup(lock: str, runtime: str) -> None:
    """Refuse when the setup installs another PyAV than the one these sources belong to."""
    if f"\nversion={PYTHON}." not in runtime:
        raise Refused(
            f"the setup no longer bundles Python {PYTHON}, so perhaps not PyAV {PYAV} either: "
            "bring SOURCES and THIRD_PARTY_NOTICES.md up to date"
        )
    if f'name = "av"\nversion = "{PYAV}"\n' not in lock:
        raise Refused(
            f"uv.lock no longer holds PyAV {PYAV}: bring SOURCES and THIRD_PARTY_NOTICES.md up to date"
        )


def digest_of(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def download(source: Source, to: Path) -> None:
    """Write what the address answers to `to`, whole or not at all."""
    part = to.with_name(to.name + ".part")
    asked = urllib.request.Request(source.url, headers={"User-Agent": "release-sources"})
    try:
        with urllib.request.urlopen(asked, timeout=TIMEOUT_S) as answer, part.open("wb") as file:
            while chunk := answer.read(CHUNK):
                file.write(chunk)
        part.replace(to)
    except (OSError, http.client.HTTPException) as error:
        part.unlink(missing_ok=True)
        raise Refused(f"{source.what} did not download from {source.url}: {error}") from error


def fetch(source: Source, cache: Path) -> Path:
    """The source's archive, from the cache or its address, its SHA-256 checked either way."""
    path = cache / source.file
    if path.exists() and digest_of(path) == source.sha256:
        return path
    say(f"downloading {source.what}")
    download(source, path)
    actual = digest_of(path)
    if actual != source.sha256:
        path.unlink()
        raise Refused(f"{source.url} has SHA-256 {actual}, not the pinned {source.sha256}")
    return path


def contents(sources: tuple[Source, ...]) -> str:
    """SOURCES.txt: what each file is, where it came from, its SHA-256."""
    head = (
        "The sources of PyAV and of the libraries in av.libs, as the Smidja Studio setup\n"
        "for Windows carries them. THIRD_PARTY_NOTICES.md in the install says under which licences.\n"
        "How they are built: scripts/ and patches/ in the pyav-ffmpeg archive. In a\n"
        "mingw-w64-*.src.tar.zst it is its PKGBUILD.\n"
    )
    return head + "".join(
        f"\n{source.file}\n  {source.what}\n  {source.url}\n  SHA-256 {source.sha256}\n"
        for source in sources
    )


def pack(sources: tuple[Source, ...], cache: Path, output: Path) -> None:
    """One zip of them all and SOURCES.txt, stored as they are: they are compressed already."""
    cache.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    files = [fetch(source, cache) for source in sources]
    part = output.with_name(output.name + ".part")
    with zipfile.ZipFile(part, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr(zipfile.ZipInfo("SOURCES.txt", STAMP), contents(sources))
        for path in files:
            entry = zipfile.ZipInfo(path.name, STAMP)
            entry.file_size = path.stat().st_size
            with path.open("rb") as file, archive.open(entry, "w") as into:
                while chunk := file.read(CHUNK):
                    into.write(chunk)
    part.replace(output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-o", "--output", type=Path, required=True, help="the zip to write")
    parser.add_argument(
        "--cache", type=Path, default=CACHE, help="where downloads are kept (installer/build/cache)"
    )
    args = parser.parse_args(argv)
    try:
        check_setup(
            (APP / "uv.lock").read_text(encoding="utf-8"),
            (APP / "installer" / "runtime.lock").read_text(encoding="utf-8"),
        )
        pack(SOURCES, args.cache, args.output)
    except Refused as refusal:
        print(f"sources refused: {refusal}", file=sys.stderr)
        return 1
    say(f"{args.output} ({args.output.stat().st_size / CHUNK:,.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
