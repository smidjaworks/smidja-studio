# Third-party notices

Smidja Studio is MIT-licensed (see [LICENSE](LICENSE)). The repository also carries code
written by others, under their own licences:

| what                                     | where                                                        | licence | notice                                                                                     |
|------------------------------------------|--------------------------------------------------------------|---------|--------------------------------------------------------------------------------------------|
| Preact 11.2.0 (core, hooks, jsx-runtime) | `apps/asset-workbench/src/asset_workbench/ui/static/vendor/` | MIT     | [LICENSE-preact](apps/asset-workbench/src/asset_workbench/ui/static/vendor/LICENSE-preact) |
| htm 3.1.1                                | `apps/asset-workbench/src/asset_workbench/ui/static/vendor/` | MIT     | the header of `htm.module.js`                                                              |

Everything else the projects use is not in the repository. uv installs the Python packages
from PyPI, and `npx` fetches esbuild from npm on the app's first start. Each comes with its own
licence. Every project's `uv.lock` lists its Python packages.

The models the app drives in ComfyUI are not part of it either; you download them yourself,
under their own licences. The guide's *Models and licences* page sums up what each one allows.
