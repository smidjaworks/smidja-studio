"""Edit's frame model in the page (stages/edit/model/): the layer stack composites exactly as the
fixed base + mask + paint did, a hidden or faded layer counts for nothing or part, and the history's
two ops undo and redo any layer."""

from __future__ import annotations

from e2e.frames.test_edit_tools import open_edit


def model_run(page, script: str):
    """Run `script` with the model's modules in scope as `layers` and `history`; its value comes back."""
    return page.evaluate(
        "async (script) => {"
        " const layers = await import('/build-ui/stages/edit/model/layers.js');"
        " const history = await import('/build-ui/stages/edit/model/history.js');"
        " return await new Function('layers', 'history', script)(layers, history); }",
        script,
    )


FRAME = """
  const width = 7, height = 5, n = width * height;
  let seed = 7;
  const rand = () => (seed = (seed * 16807) % 2147483647) % 256;
  const fill = (len) => Uint8ClampedArray.from({ length: len }, rand);
  const frame = { width, height, source: fill(n * 4), sourceOp: null, layers: [] };
  frame.layers = layers.DEFAULT_STACK.map(([id, kind]) => layers.makeLayer(frame, id, kind));
  frame.layers[0].data = fill(n);
  const paint = fill(n * 4);
  for (let i = 0; i < n; i += 3) paint[i * 4 + 3] = 0;  // some pixels unpainted
  frame.layers[1].data = paint;
  const drawn = () => {
    const out = new ImageData(width, height);
    layers.composite(frame, out, { x: 0, y: 0, w: width, h: height });
    return Array.from(out.data);
  };
"""


def test_the_stack_composites_as_base_mask_and_paint_always_did(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    same = model_run(page, FRAME + """
      // The formula pixels.js used before the stack, for every pixel.
      const base = frame.source, mask = frame.layers[0].data, out = new Uint8ClampedArray(n * 4);
      for (let i = 0; i < n; i++) {
        const j = i * 4, ap = paint[j + 3];
        if (ap === 0) { out.set([base[j], base[j + 1], base[j + 2], mask[i]], j); continue; }
        const sa = ap / 255, ba = (mask[i] / 255) * (1 - sa), oa = sa + ba;
        out.set([0, 1, 2].map((c) => (paint[j + c] * sa + base[j + c] * ba) / oa).concat([oa * 255]), j);
      }
      return JSON.stringify(drawn()) === JSON.stringify(Array.from(out));
    """)
    assert same is True


def test_a_hidden_layer_counts_for_nothing_and_a_faded_one_for_part(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    result = model_run(page, FRAME + """
      const all = drawn();
      frame.layers[1].visible = false;
      const noPaint = drawn();
      frame.layers[0].visible = false;
      const source = drawn();
      frame.layers[0].visible = true;
      frame.layers[0].opacity = 0.5;
      const half = drawn();
      const a = frame.source[3], m = frame.layers[0].data[0];
      return {
        changed: JSON.stringify(all) !== JSON.stringify(noPaint),
        sourceShows: JSON.stringify(source) === JSON.stringify(Array.from(frame.source)),
        halfAlpha: Math.abs(half[3] - (a + (m - a) * 0.5)) <= 1,
      };
    """)
    assert result == {"changed": True, "sourceShows": True, "halfAlpha": True}


def test_a_patch_and_a_swap_undo_and_redo_any_layer(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    result = model_run(page, FRAME + """
      history.startHistory(frame);
      const start = drawn();
      const before = history.layersNow(frame, ["paint"]);
      frame.layers[1].data.fill(255, 0, 8);
      history.recordPatch(frame, "paint", ["paint"], { x: 0, y: 0, w: 2, h: 1 }, before);
      const painted = drawn();
      history.recordSwap(frame, "reset", (f) => layers.setSource(f, new Uint8ClampedArray(n * 4), null));
      const swapped = drawn();
      history.jumpTo(frame, 1);
      const back = drawn();
      history.jumpTo(frame, 3);
      return {
        steps: frame.ops.map((op) => op.type),
        undone: JSON.stringify(back) === JSON.stringify(start),
        redone: JSON.stringify(drawn()) === JSON.stringify(swapped),
        moved: JSON.stringify(painted) !== JSON.stringify(start),
      };
    """)
    assert result == {"steps": ["open", "patch", "swap"], "undone": True, "redone": True, "moved": True}
