# Third-party notices

Smidja Studio is MIT-licensed (see [LICENSE](LICENSE)). The repository also carries code
written by others, under their own licences:

| what                                                                    | where                                                                      | licence                     | notice                                                                                                                 |
| ----------------------------------------------------------------------- | -------------------------------------------------------------------------- | --------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Preact 11.2.0 (core, hooks, jsx-runtime)                                | `apps/asset-workbench/src/asset_workbench/ui/static/vendor/`               | MIT                         | [LICENSE-preact](apps/asset-workbench/src/asset_workbench/ui/static/vendor/LICENSE-preact)                             |
| Lucide icons, the page's icons copied by hand                           | `apps/asset-workbench/src/asset_workbench/ui/static/ui/icons.tsx`          | ISC; those from Feather MIT | [LICENSE-lucide](apps/asset-workbench/src/asset_workbench/ui/static/ui/LICENSE-lucide)                                 |
| Aileron Regular, a typeface by Sora Sagano                              | `tools/contact-sheet/src/contact_sheet/fonts/`                             | No Rights Reserved          | [README](tools/contact-sheet/src/contact_sheet/fonts/README.md)                                                        |
| ComfyUI workflow templates by Comfy Org, some changed or exported again | `apps/asset-workbench/src/asset_workbench/starters/`, `samples/workflows/` | MIT                         | [LICENSE-comfy-workflow-templates](apps/asset-workbench/src/asset_workbench/starters/LICENSE-comfy-workflow-templates) |

The licence texts in `apps/asset-workbench/installer/licenses/` are copies, for the Windows setup below. Everything else the projects use is not in the repository. uv installs the Python packages
from PyPI, and `npx` fetches esbuild from npm on the app's first start. Each comes with its own
licence. Every project's `uv.lock` lists its Python packages.

The models the app drives in ComfyUI are not part of it either; you download them yourself,
under their own licences. The guide's *Models and licences* page sums up what each one allows.

## What the Windows setup carries

`SmidjaStudio-Setup-<version>.exe` installs other people's work beside Smidja Studio's own. Paths are
under the folder it was installed to; the licence texts named without a path are in `licenses\`, and
this file and Smidja Studio's own `LICENSE.txt` are at the top.

| what                                                      | where                                                 | licence                                       | its text                                            |
| --------------------------------------------------------- | ----------------------------------------------------- | --------------------------------------------- | --------------------------------------------------- |
| Python 3.11.9, python.org's embeddable package            | `runtime\`                                            | PSF licence, and those of the libraries in it | `runtime\LICENSE.txt`                               |
| the Python packages of `apps/asset-workbench/uv.lock`     | `runtime\Lib\site-packages\`                          | each its own                                  | each package's `*.dist-info\` folder                |
| the FFmpeg libraries inside PyAV                          | `runtime\Lib\site-packages\av.libs\`                  | see below                                     | listed library by library below                     |
| the Go standard library and runtime                       | in `Smidja Studio.exe`                                | BSD-3-Clause                                  | `go.txt`                                            |
| golang.org/x/sys 0.50.0                                   | in `Smidja Studio.exe`                                | BSD-3-Clause                                  | `golang.org-x-sys.txt`                              |
| Wails 3.1.0                                               | in `Smidja Studio.exe`                                | MIT                                           | `wails.txt`                                         |
| the WebView2 loader and the file dialogs inside Wails     | in `Smidja Studio.exe`                                | ISC; MIT                                      | `wails-webview2loader.txt`, `wails-file-dialog.txt` |
| go-ole 1.3.0                                              | in `Smidja Studio.exe`                                | MIT                                           | `go-ole.txt`                                        |
| the bundled ComfyUI workflows, from Comfy Org's templates | `runtime\Lib\site-packages\asset_workbench\starters\` | MIT                                           | `comfy-workflow-templates.txt`                      |

numpy's text also covers the OpenBLAS and GCC runtime libraries in its wheel. `logfire-api` says it is
MIT-licensed but ships no text of its own.

### FFmpeg, x264 and x265

PyAV 18.1.1 itself is BSD-3-Clause. Its Windows wheel, which the setup installs unchanged from PyPI, brings a
build of FFmpeg 8.1.3 in `av.libs\`, made by the PyAV project. That build is linked to **x264** (core
165) and **x265** (it names itself `4.3+1-e9b8812`), both under the GNU General Public License,
version 2 or later. FFmpeg calls itself "LGPL version 3 or later" there, because the PyAV
project's patch takes the two off the list of libraries FFmpeg's `configure` counts as GPL. FFmpeg's
own [legal page](https://ffmpeg.org/legal.html) says the GPL applies to all of FFmpeg when GPL parts are
used, so take the FFmpeg libraries in the setup as under the **GNU General Public License, version 3 or
later**. Smidja Studio stays free and open source, which is why it may carry them
([ADR 0012](https://github.com/smidjaworks/smidja-studio/blob/main/docs/adr/0012-open-source-and-free.md)).

They come without any warranty. You may replace them: they are separate DLLs.

**Their source** is beside the setup you downloaded: `SmidjaStudio-Setup-<version>-sources.zip`, on the same
[release](https://github.com/smidjaworks/smidja-studio/releases). It holds the source of every library in
the table below, PyAV's own, and the scripts and patches they are built with. `SOURCES.txt` in it says
where each file came from and its SHA-256. The main ones, where they were taken from:

- FFmpeg 8.1.3: <https://ffmpeg.org/releases/ffmpeg-8.1.3.tar.xz>
- the scripts and patches PyAV builds it with: <https://github.com/PyAV-Org/pyav-ffmpeg>, release
  [8.1.3-1](https://github.com/PyAV-Org/pyav-ffmpeg/tree/11aa2e28d0f07657da5f7256ba59e1e9214f9009).
  `scripts/pkg.py` there names the source of the libraries built in
- x264, as those scripts name it:
  <https://code.videolan.org/videolan/x264/-/archive/b35605ace3ddf7c1a5d67a2eb553f034aef41d55/x264-b35605ace3ddf7c1a5d67a2eb553f034aef41d55.tar.bz2>
- x265, as those scripts name it: <https://github.com/Multicorewareinc/x265/releases/download/4.3/x265_4.3.tar.gz>
- libiconv, zlib, winpthreads and the GCC runtimes, which come from MSYS2: <https://repo.msys2.org/mingw/sources/>
- PyAV 18.1.1: <https://github.com/PyAV-Org/PyAV/tree/v18.1.1>, or its source package on PyPI

### Every library in `av.libs`

| library                                                                                   | version                               | licence                                                                     | its text                                   |
| ----------------------------------------------------------------------------------------- | ------------------------------------- | --------------------------------------------------------------------------- | ------------------------------------------ |
| FFmpeg (`avcodec`, `avdevice`, `avfilter`, `avformat`, `avutil`, `swresample`, `swscale`) | 8.1.3                                 | GPL-3.0-or-later as built here, see above                                   | `GPL-3.0.txt`, `LGPL-3.0.txt`              |
| x264                                                                                      | core 165                              | GPL-2.0-or-later                                                            | `GPL-2.0.txt`                              |
| x265                                                                                      | 4.3 (it names itself `4.3+1-e9b8812`) | GPL-2.0-or-later                                                            | `GPL-2.0.txt`                              |
| LAME, as bwlame, inside `avcodec`                                                         | 4.1.0                                 | LGPL-2.0-or-later                                                           | `LGPL-2.1.txt`                             |
| libiconv                                                                                  | 1.19                                  | LGPL-2.1-or-later                                                           | `LGPL-2.1.txt`                             |
| the GCC runtimes (`libgcc_s_seh`, `libstdc++`)                                            | 16.2.0                                | GPL-3.0-or-later with the GCC Runtime Library Exception                     | `GPL-3.0.txt`, `GCC-runtime-exception.txt` |
| winpthreads, and mingw-w64's startup code in every DLL                                    | 14.0.0.r426                           | MIT and BSD-3-Clause; several permissive ones                               | `mingw-w64.txt`                            |
| dav1d                                                                                     | 1.5.4                                 | BSD-2-Clause                                                                | `dav1d.txt`                                |
| libvmaf                                                                                   | 3.2.1                                 | BSD-2-Clause-Patent; parts BSD, MIT and ISC                                 | `libvmaf.txt`                              |
| libvpl                                                                                    | 2.17.0                                | MIT                                                                         | `libvpl.txt`                               |
| libvpx                                                                                    | 1.17.0                                | BSD-3-Clause                                                                | `libvpx.txt`                               |
| libwebp, with `libwebpmux` and `libsharpyuv`                                              | 1.6.0                                 | BSD-3-Clause                                                                | `libwebp.txt`                              |
| Opus                                                                                      | 1.6.1                                 | BSD-3-Clause                                                                | `opus.txt`                                 |
| SVT-AV1                                                                                   | 4.3.0                                 | BSD-3-Clause-Clear, with the AOM Patent License 1.0; parts BSD, MIT and ISC | `svt-av1.txt`                              |
| zlib                                                                                      | 1.3.2                                 | Zlib                                                                        | `zlib.txt`                                 |
| nv-codec-headers, inside FFmpeg                                                           | 13.0.19.1                             | MIT                                                                         | `nv-codec-headers.txt`                     |
| AMF headers, inside FFmpeg                                                                | 1.5.3                                 | MIT                                                                         | `amf-headers.txt`                          |

Where a text covers more than one part of a library, a `==== file ====` line names the file of its source
that each was taken from.
