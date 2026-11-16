# Prompts

The LLM writes a batch of prompts from an anchor, a picture or an idea. You edit and cull them, and generate renders what is left. The prompts follow the pipeline: words for an image, a start picture for an image-to-video clip, lyrics and a caption for music.

## Writing a batch

- The writer is one line over the list: what to write about, the target model, how many, and the write button. **From an image** sits inside the idea field.
- The write button says what it does: **add 8**, **refill 2 culled** or **replace all 8**. Its arrow switches between them; replace all can be undone for 30 seconds.
- The rules and axes fold under the line. Folded, the line still shows what they are set to.
- **From an image**: pick a picture and the LLM describes it. Tick the lines to add to the anchor or the rules. While renders wait, it waits its turn after them, and the dialog says its place in line. Not yet tried with a real model.
- **Clip prompts**: pick renders or pictures, and each becomes a clip prompt that starts from that picture.

## Your own prompts

- **+ my own** opens one field. Type a prompt, or paste a numbered list, bulleted list or one prompt a line: each item becomes a prompt.
- **A prompt matrix**: choices in braces, `chibi {fire|ice} {fox|wolf} mage`, add a prompt for every combination (here four), each labelled with the words it took (`fire · fox`). An empty choice, `{big|} slime`, gives the prompt with and without the word. `\{` writes a brace.
- The prompts it will add show under the field. Untick one to leave it out. More than 64 asks you to tick that you want them all.
- Give them a label (it goes in front), tags, and tick **also add them to the game's saved prompts** to keep them there too.
- **Ways to write several** sits beside the field, with examples to try. Hide it if you know them.
- Ctrl+Enter adds, Esc closes.

## The list

- A table: a box to select, the number, label, the prompt on one line, its takes, its state (new, rewritten, yours, saved, rendered, edited, kept, culled) and its actions on the row under the pointer.
- The list saves as you edit. There is no save button.
- Click a prompt, or press Enter, to edit its label, text and tags in place. Enter keeps the change, Esc leaves it as it was.
- Select rows to render, add to saved prompts, copy to another tab or remove them together. Esc clears the selection.
- Keys: ↑ ↓ move, X selects, Enter edits, R renders, D deletes. Change them in settings › keys.
- Filter the list by label or text.

## Each row

- Render it, copy it, add it to saved prompts, keep or cull it, or remove it.
- **Rewrite**: a nudge (shorter, different pose, more detail) or your own words. **Edit this one** shows only what changed before you use it. The old text stays for undo.
- **Refine**: render, describe and improve in rounds (up to 5 automatic ones) until the render matches what you asked for, or a reference picture.

## Saved prompts

- **Saved prompts** in the head opens a drawer of the game's saved prompts and styles. Search them and add them to the batch. A style adds one more clause to a prompt.
- The prompts place on the rail shows them as a full page. Each prompt has tags, its versions with a diff and restore, and its variations. You can save searches and copy prompts from another game.

## Other

- **Copy to tab**, in the selection bar, puts the selected prompts into another generate tab, or a new one.
- **Download prompts.json**, under ⋯ in the list's head, is for the `forge-prompts` and `batch-comfy` tools.
- For music, a prompt is a song's caption and its lyrics travel with it. **What the writer is given** picks what you hand it: an idea, *my lyrics* (kept word for word), or *instrumental*. Editing a song opens **caption** and **lyrics** tabs. A music pipeline has not yet been tried on a real ComfyUI.
