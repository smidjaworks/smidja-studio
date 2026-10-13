# asset-workbench examples

Unlike the command-line tools, asset-workbench is a browser app whose two heavy
stages need live backends — an OpenAI-compatible LLM for the prompts and a
running ComfyUI for the renders — so there is nothing to render into a committed
`out/`. What *is* runnable without either is the command surface, and a sample
workflow you can point the app at.

`input/workflow.json` is a minimal SDXL txt2img graph in ComfyUI's **API format**,
the same shape the app auto-maps.

Run them:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

## 1. The command surface

```powershell
uv run asset-workbench --help
```

Prints the usage: the optional workspace folder, `--stage`, `--port`, and
`--no-browser`, plus a description of the stages and where settings live.

## 2. The full flow

1. Start it: `uv run asset-workbench my-sprites` (a browser opens).
2. **Open** the folder, or pass it on the command line.
3. In **settings**, set the LLM endpoint and model, the ComfyUI host, and point
   the workflow folder at `examples/input`.
4. **Pipeline**: import or pick `workflow.json`.
5. **Prompts**: type an anchor like *"a 2D pixel art sprite of a deer, side view,
   flat white background"*, choose a count, and generate. Edit and save.
6. **Generate**: set a size and seed strategy, and render all the prompts.
7. **Gallery**: keep the good ones and save them into your library folder.

Every step is the same work `forge-prompts` and `batch-comfy` do on the command
line, so a `renders/` folder made here is readable by those tools and vice versa, and the prompts
page's **export** downloads the batch as a `prompts.json` they read.
