"""Edit's frame model in the page (stages/edit/model/): the layer stack composites exactly as the
fixed base + mask + paint did, a hidden or faded layer counts for nothing or part, and the history's
two ops undo and redo any layer; the set's layout lays every frame out, a step at a time."""

from __future__ import annotations

from e2e.frames.test_edit_tools import open_edit


def model_run(page, script: str):
    """Run `script` with the model's modules in scope as `layers`, `history` and `layout`; its value comes back."""
    return page.evaluate(
        "async (script) => {"
        " const layers = await import('/stages/build/edit/model/layers.js');"
        " const history = await import('/stages/build/edit/model/history.js');"
        " const layout = await import('/stages/build/edit/model/layout.js');"
        " return await new Function('layers', 'history', 'layout', script)(layers, history, layout); }",
        script,
    )


FRAME = """
  const width = 7, height = 5, n = width * height;
  let seed = 7;
  const rand = () => (seed = (seed * 16807) % 2147483647) % 256;
  const fill = (len) => Uint8ClampedArray.from({ length: len }, rand);
  const frame = { width, height, source: fill(n * 4), sourceOp: null, layers: [] };
  frame.layers = [["mask", "mask"], ["paint", "pixels"]].map(([id, kind]) => layers.makeLayer(frame, id, kind));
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
    same = model_run(
        page,
        FRAME
        + """
      // The formula pixels.js used before the stack, for every pixel.
      const base = frame.source, mask = frame.layers[0].data, out = new Uint8ClampedArray(n * 4);
      for (let i = 0; i < n; i++) {
        const j = i * 4, ap = paint[j + 3];
        if (ap === 0) { out.set([base[j], base[j + 1], base[j + 2], mask[i]], j); continue; }
        const sa = ap / 255, ba = (mask[i] / 255) * (1 - sa), oa = sa + ba;
        out.set([0, 1, 2].map((c) => (paint[j + c] * sa + base[j + c] * ba) / oa).concat([oa * 255]), j);
      }
      return JSON.stringify(drawn()) === JSON.stringify(Array.from(out));
    """,
    )
    assert same is True


def test_a_hidden_layer_counts_for_nothing_and_a_faded_one_for_part(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    result = model_run(
        page,
        FRAME
        + """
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
    """,
    )
    assert result == {"changed": True, "sourceShows": True, "halfAlpha": True}


def test_a_patch_and_a_swap_undo_and_redo_any_layer(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    result = model_run(
        page,
        FRAME
        + """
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
    """,
    )
    assert result == {
        "steps": ["open", "patch", "swap"],
        "undone": True,
        "redone": True,
        "moved": True,
    }


def test_the_sets_layout_lays_every_frame_out_and_its_steps_undo(workbench, page, tmp_path):
    """Adding, moving, merging and deleting a layer changes every frame held, and each is one step
    that undoes and redoes; the seq tells a layout step from a frame's."""
    open_edit(workbench, page, tmp_path)
    found = model_run(
        page,
        """
      const make = (index) => {
        const f = { index, width: 2, height: 1, source: new Uint8ClampedArray([9, 9, 9, 255, 9, 9, 9, 255]), sourceOp: null, layers: [] };
        f.orig = f.source.slice();
        return f;
      };
      const lay = layout.defaultLayout();
      const frames = new Map([[0, make(0)], [1, make(1)]]);
      frames.forEach((f) => layout.conform(f, lay));
      const ids = (f) => f.layers.map((l) => l.id).join(",");
      const out = { start: ids(frames.get(0)) };
      const slot = { id: "paint-2", kind: "pixels", name: "shine", visible: true, opacity: 1 };
      layout.doLayout(lay, frames, { type: "add", label: "new layer", slot, at: 2, data: null });
      out.added = ids(frames.get(1));
      frames.get(0).layers[2].data.set([0, 0, 255, 255], 0);
      frames.get(0).layers[1].data.set([255, 0, 0, 255], 0);
      layout.doLayout(lay, frames, { type: "move", label: "move", from: 2, to: 1 });
      out.moved = ids(frames.get(0));
      // shine (blue) is now under paint (red): merging paint down lays red over blue.
      const up = layers.layerOf(frames.get(0), "paint"), low = layers.layerOf(frames.get(0), "paint-2");
      const data = new Map([[0, { upper: up.data.slice(), lowerBefore: low.data.slice(), lowerAfter: layout.mergedData(frames.get(0), up, low) }]]);
      layout.doLayout(lay, frames, { type: "merge", label: "merge", upper: { ...layout.slotOf(lay, "paint") }, at: 2, lower: "paint-2", data });
      out.merged = ids(frames.get(0));
      out.mergedPx = Array.from(layers.layerOf(frames.get(0), "paint-2").data.slice(0, 4));
      layout.stepLayout(lay, frames, -1);
      out.unmerged = ids(frames.get(0)) + " " + Array.from(layers.layerOf(frames.get(0), "paint").data.slice(0, 4));
      layout.stepLayout(lay, frames, -1);
      layout.stepLayout(lay, frames, -1);
      out.back = ids(frames.get(1)) + " " + lay.active;
      layout.stepLayout(lay, frames, 1);
      out.redone = ids(frames.get(1));
      const seqLayout = layout.undoable(lay).seq;
      const f = frames.get(0);
      history.startHistory(f);
      history.recordSwap(f, "x", () => {});
      out.later = f.ops[1].seq > seqLayout;
      out.canRemoveOnlyMask = layout.canRemove(lay, "mask");
      return out;
    """,
    )
    assert found == {
        "start": "mask,paint",
        "added": "mask,paint,paint-2",
        "moved": "mask,paint-2,paint",
        "merged": "mask,paint-2",
        "mergedPx": [255, 0, 0, 255],
        "unmerged": "mask,paint-2,paint 255,0,0,255",
        "back": "mask,paint paint",
        "redone": "mask,paint,paint-2",
        "later": True,
        "canRemoveOnlyMask": False,
    }


def test_an_undone_remove_or_merge_lays_the_layer_back_where_it_was(workbench, page, tmp_path):
    """A layer removed or merged down from the middle of the stack comes back in the middle on
    undo, not on top: an op's `at` is its layer's place, its `time` when it was done."""
    open_edit(workbench, page, tmp_path)
    found = model_run(
        page,
        """
      const f = { index: 0, width: 1, height: 1, source: new Uint8ClampedArray([9, 9, 9, 255]), sourceOp: null, layers: [] };
      f.orig = f.source.slice();
      const lay = layout.defaultLayout();
      const frames = new Map([[0, f]]);
      frames.forEach((fr) => layout.conform(fr, lay));
      const ids = () => lay.layers.map((l) => l.id).join(",");
      const slot = (id) => ({ id, kind: "pixels", name: id, visible: true, opacity: 1 });
      layout.doLayout(lay, frames, { type: "add", label: "new", slot: slot("paint-2"), at: 2, data: null });
      layout.doLayout(lay, frames, { type: "add", label: "new", slot: slot("paint-3"), at: 3, data: null });
      const out = { start: ids() };
      const middle = { ...layout.slotOf(lay, "paint-2") };
      layout.doLayout(lay, frames, { type: "remove", label: "delete", slot: middle, at: 2, data: null });
      out.removed = ids();
      out.stamped = typeof layout.undoable(lay).time === "number" && layout.undoable(lay).at === 2;
      layout.stepLayout(lay, frames, -1);
      out.unremoved = ids();
      const up = layers.layerOf(f, "paint-2"), low = layers.layerOf(f, "paint");
      const data = new Map([[0, { upper: up.data.slice(), lowerBefore: low.data.slice(), lowerAfter: layout.mergedData(f, up, low) }]]);
      layout.doLayout(lay, frames, { type: "merge", label: "merge", upper: middle, at: 2, lower: "paint", data });
      out.merged = ids();
      layout.stepLayout(lay, frames, -1);
      out.unmerged = ids();
      out.frame = f.layers.map((l) => l.id).join(",");
      return out;
    """,
    )
    assert found == {
        "start": "mask,paint,paint-2,paint-3",
        "removed": "mask,paint,paint-3",
        "stamped": True,
        "unremoved": "mask,paint,paint-2,paint-3",
        "merged": "mask,paint,paint-3",
        "unmerged": "mask,paint,paint-2,paint-3",
        "frame": "mask,paint,paint-2,paint-3",
    }
