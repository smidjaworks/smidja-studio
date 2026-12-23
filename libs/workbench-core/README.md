# workbench-core

The localhost scaffolding asset-workbench serves on, kept apart from its
pages and routes. sprite-workbench used it too while it was an app of its own.
It is a library only: no command, no pages of its own. The command-line
tools do not depend on it.

## What it holds

| Module          | What it gives                                                             |
| --------------- | ------------------------------------------------------------------------- |
| `server.py`     | `LocalServer` (uvicorn bound to 127.0.0.1 on construction) and `serve()`  |
| `middleware.py` | `install_middleware(app)`: the loopback-only guard and `//` collapsing    |
| `jsonstore.py`  | `JsonFile` (a JSON document read and changed under a lock), `read_json` (a lenient read for a file only looked at: empty when missing, broken or of the other shape), both through [workbench-fs](../workbench-fs/README.md), so polling a file never fails a save of it; `write_atomic` and `write_atomic_bytes` are workbench-fs's |

The loopback-only guard refuses any request whose `Host` is not loopback (DNS
rebinding), any state change whose `Origin` is not the page the server
served, and any request the browser marks `Sec-Fetch-Site: cross-site` (a GET
too, so another site's `<img>` cannot make the server touch a path), except a
link that opens the page itself at `/`.

## Setup

```powershell
cd workbench-core
uv sync
```

## Use as a library

```python
from fastapi import FastAPI
from workbench_core import LocalServer, install_middleware, serve

app = FastAPI(redirect_slashes=False)
install_middleware(app)
server = LocalServer(app, port=0)
url = f"http://127.0.0.1:{server.server_address[1]}/"
serve(server, f"serving at {url}", url)
```

A consumer lists it as an editable path source in its `pyproject.toml`:

```toml
[tool.uv.sources]
workbench-core = { path = "../../libs/workbench-core", editable = true }
workbench-fs = { path = "../../libs/workbench-fs", editable = true }
```

## Tests

```powershell
uv run pytest
```
