# Third-party notices

Smidja Studio is MIT-licensed (see [LICENSE](LICENSE)). The repository also carries code
written by others, under their own licences:

| what                                          | where                                                             | licence                     | notice                                                                                     |
| --------------------------------------------- | ----------------------------------------------------------------- | --------------------------- | ------------------------------------------------------------------------------------------ |
| Preact 11.2.0 (core, hooks, jsx-runtime)      | `apps/asset-workbench/src/asset_workbench/ui/static/vendor/`      | MIT                         | [LICENSE-preact](apps/asset-workbench/src/asset_workbench/ui/static/vendor/LICENSE-preact) |
| Lucide icons, the page's icons copied by hand | `apps/asset-workbench/src/asset_workbench/ui/static/ui/icons.tsx` | ISC; those from Feather MIT | [LICENSE-lucide](apps/asset-workbench/src/asset_workbench/ui/static/ui/LICENSE-lucide)     |

The licence texts of the GPL and the LGPL in `apps/asset-workbench/installer/licenses/` are copies, for
the Windows setup below. Everything else the projects use is not in the repository. uv installs the Python packages
from PyPI, and `npx` fetches esbuild from npm on the app's first start. Each comes with its own
licence. Every project's `uv.lock` lists its Python packages.

The models the app drives in ComfyUI are not part of it either; you download them yourself,
under their own licences. The guide's *Models and licences* page sums up what each one allows.

## What the Windows setup carries

`SmidjaStudio-Setup-<version>.exe` installs other people's work beside Smidja Studio's own. Paths are
under the folder it was installed to; the licence texts named without a path are in `licenses\`, and
this file and Smidja Studio's own `LICENSE.txt` are at the top.

| what                                                  | where                                | licence                                       | its text                                            |
| ----------------------------------------------------- | ------------------------------------ | --------------------------------------------- | --------------------------------------------------- |
| Python 3.11.9, python.org's embeddable package        | `runtime\`                           | PSF licence, and those of the libraries in it | `runtime\LICENSE.txt`                               |
| the Python packages of `apps/asset-workbench/uv.lock` | `runtime\Lib\site-packages\`         | each its own                                  | each package's `*.dist-info\` folder                |
| the FFmpeg libraries inside PyAV                      | `runtime\Lib\site-packages\av.libs\` | see below                                     | `GPL-3.0.txt`, `GPL-2.0.txt`, `LGPL-3.0.txt`        |
| the Go standard library and runtime                   | in `Smidja Studio.exe`               | BSD-3-Clause                                  | `go.txt`                                            |
| golang.org/x/sys 0.50.0                               | in `Smidja Studio.exe`               | BSD-3-Clause                                  | `golang.org-x-sys.txt`                              |
| Wails 3.1.0                                           | in `Smidja Studio.exe`               | MIT                                           | `wails.txt`                                         |
| the WebView2 loader and the file dialogs inside Wails | in `Smidja Studio.exe`               | ISC; MIT                                      | `wails-webview2loader.txt`, `wails-file-dialog.txt` |
| go-ole 1.3.0                                          | in `Smidja Studio.exe`               | MIT                                           | `go-ole.txt`                                        |

numpy's text also covers the OpenBLAS and GCC runtime libraries in its wheel. `logfire-api` says it is
MIT-licensed but ships no text of its own.

### FFmpeg, x264 and x265

PyAV 18.1.0 itself is BSD-3-Clause. Its Windows wheel, which the setup installs unchanged from PyPI, brings a
build of FFmpeg 8.1.2 in `av.libs\`, made by the PyAV project. That build is linked to **x264** (core
165) and **x265** (it names itself `4.2+1-e444744`), both under the GNU General Public License,
version 2 or later. FFmpeg calls itself "LGPL version 3 or later" there, because the PyAV
project's patch takes the two off the list of libraries FFmpeg's `configure` counts as GPL. FFmpeg's
own [legal page](https://ffmpeg.org/legal.html) says the GPL applies to all of FFmpeg when GPL parts are
used, so take the FFmpeg libraries in the setup as under the **GNU General Public License, version 3 or
later**. Smidja Studio stays free and open source, which is why it may carry them
([ADR 0012](https://github.com/smidjaworks/smidja-studio/blob/main/docs/adr/0012-open-source-and-free.md)).

They come without any warranty. You may replace them: they are separate DLLs.

Where the source is:

- FFmpeg 8.1.2: <https://ffmpeg.org/releases/ffmpeg-8.1.2.tar.xz>
- the scripts and patches PyAV builds it with: <https://github.com/PyAV-Org/pyav-ffmpeg>, as of
  [cf545d9](https://github.com/PyAV-Org/pyav-ffmpeg/tree/cf545d99347ea17cd00ac72f0a3c3cb137399eca),
  the commit that moved to FFmpeg 8.1.2. `scripts/pkg.py` there names the source of every library built in
- x264, as those scripts name it:
  <https://code.videolan.org/videolan/x264/-/archive/b35605ace3ddf7c1a5d67a2eb553f034aef41d55/x264-b35605ace3ddf7c1a5d67a2eb553f034aef41d55.tar.bz2>
- x265, as those scripts name it: <https://bitbucket.org/multicoreware/x265_git/downloads/x265_4.2.tar.gz>
- PyAV 18.1.0: <https://github.com/PyAV-Org/PyAV/tree/v18.1.0>, or its source package on PyPI

The same folder holds the other libraries that build uses: dav1d, LAME, libiconv, libvpl, libvpx, libwebp,
opencore-amr, Opus, SVT-AV1, zlib, and the GCC and winpthreads runtimes.
