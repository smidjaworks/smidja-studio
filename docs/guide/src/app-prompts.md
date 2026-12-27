# Prompts

The prompts step is where you get the words ready before anything is rendered. It is the middle step of [Generate](app-generate.md), between choosing a pipeline and rendering. You end up with a batch: the list of prompts the render step sends through the pipeline, one or more renders each.

You can have the LLM write the batch for you, from an anchor (a base prompt the others are variations of), from a rough idea or from a picture. You can also type or paste prompts of your own, with no model involved. Either way you then edit the list, throw out what you do not want, and render what is left. To see it done, watch [Make the character](guide.md#make-the-character) in the guide.

The step follows the tab's pipeline. For an image pipeline the prompts are words. For a video pipeline that starts from a picture, each prompt is written from a picture and the clip starts from it. A video pipeline without a start picture takes words written for a clip. For a music pipeline a prompt is a song: a caption and its lyrics.

## Writing a batch

The writer is one line over the list. From left to right it holds:

- the idea field, where you type the anchor prompt or a rough idea of what to write about (for music, the song or its lyrics),
- the target model, which decides how the prompts are worded. It starts on *Qwen image* for an image pipeline, *MiniMax H3* for a video pipeline and *MiniMax Music 3* for an audio one, until you pick another. Any forge you have added is offered here too (see [Your own target models](#your-own-target-models)),
- how many prompts to write,
- the write button.

The write button says what it will do. On an empty list it reads **write 8**. Once there are prompts it reads **add 8**, which adds new prompts after the ones you have. Its arrow switches to the other ways, each with a line on what it does: **refill 2 culled** rewrites only the prompts you culled and leaves the rest, and **replace all 8** throws the batch away and writes a new one. Replace all is the only one that loses work, so it is red and can be undone for 30 seconds. Choosing a way from the arrow never writes anything by itself.

Under the line, **rules and axes** fold away. The rules are instructions the writer applies to every prompt, such as *keep each prompt under 40 words, no background description*. The axes, separated by commas, name what should differ from one prompt to the next, such as *element, rarity tier*. Both are optional. Folded, the line still shows what they are set to, or *none*.

While the writer works, the list stays on screen and the new prompts appear as they are written. A write belongs to the tab it was started in, so another tab's prompts step is not held up by it.

### From an image

Inside the idea field sits **from an image**. Pick a picture and say what to look for: a set of labelled lines or a question in your own words, a short, normal or long answer, and how freely the model may word it. The describe pipeline, a pipeline that reads a picture and says what is in it, then describes the picture, and the answer comes back as lines. Tick the lines you want and add them to the anchor or to the rules. The dialog only reads; your batch changes only when you write.

You do not have to wait with the dialog open. Close it and the describing goes on; the jobs page holds it and a message says when it is ready. It takes its turn in the render line, the queue of work waiting for ComfyUI: asked while renders wait, the dialog says its place in line, and you can take it off the line again.

Closing the dialog loses nothing: open it again and the picture, your question, the answer and the lines you ticked are as you left them, until you insert them.

A question you ask often can be saved as a preset by naming it.

### Clip prompts

For a video pipeline that starts from a picture, you choose the pictures and each one becomes a clip prompt that starts from it. When the picture is a render, its clip prompt is written from the prompt that made it. The pictures can also come from the assets or from disk: choose several at once, drop them on the panel, or paste them. Such a picture has no prompt, so its clip is written from the words you type for it, or else from what the describe pipeline reads off it.

Each row keeps its picture and says where it came from, and **change picture** on the row offers the same three places.

## Your own prompts

**+ my own** opens a dialog with one field. What it makes is read from what you type; there is nothing to switch:

- A single prompt is one prompt.
- A pasted numbered list, a bulleted list, blocks separated by blank lines, or one prompt per line becomes one prompt for each item.
- Choices in braces become a prompt matrix, described below.

The prompts it will add are listed under the field, each with its label and a box. Untick one to leave it out. A prompt that is already in the batch, or repeated further up, is left out and says so.

You can give them a label, which goes in front of each, and tags. Tick **also add them to the game's saved prompts** to keep them there too. Beside the field, **ways to write several** shows examples you can try; hide it once you know them. **Ctrl+Enter** adds the prompts and **Esc** closes the dialog; what you wrote waits there until you add it.

### A prompt matrix

Write choices in braces, separated by bars, and you get a prompt for every combination. `chibi {fire|ice} {fox|wolf} mage` adds four prompts, each labelled with the words it took: `fire · fox`, `fire · wolf` and so on. If you typed a label, it goes before those words.

An empty choice, `{big|} slime`, gives the prompt once with the word and once without. To write a real brace or bar, put a backslash before it: `\{`, `\}`, `\|`.

A matrix grows fast. One that makes more than 64 prompts waits until you tick that you want them all, and one that makes more than 512 is refused.

## The list

The batch is a table, one row per prompt. A row shows a box to select it, its number, its label, the prompt on one line, its takes (small thumbnails of up to three of its renders, which open the assets) and its state. The actions for a row appear when you point at it or move to it with the keyboard.

The state says where a prompt stands:

- *new* or *rewritten*: just written by the LLM.
- *yours*: one you added yourself.
- *saved*: put in from the saved prompts.
- *rendered*: it has renders.
- *edited*: changed since it was rendered.
- *kept*: a render made with this text was kept in the assets.
- *culled*: marked as not wanted. A culled prompt is not rendered, and the write button's refill writes a new one in its place.

The head of the list counts the prompts and says how many are rendered and kept. The list saves as you edit: there is no save button.

Click a prompt, or press **Enter** on its row, to edit it in place. The label, the text and the tags open under the row, along with an earlier version of the text if there is one. **Enter** keeps the change, **Shift+Enter** starts a new line, and **Esc** leaves it as it was.

To work on several prompts at once, select their rows. The box in the head selects every row shown. A bar appears with **render ×N**, **add to saved prompts**, **copy to tab** and **remove N…**, which asks before it removes. **Esc** clears the selection.

The filter in the head narrows the list by label or text.

## Each row

On a row you can render it, copy its text, add it to the saved prompts, keep or cull it, or remove it. A removed prompt goes at once, and a message at the top offers **undo** for half a minute: it comes back where it was, and what you changed in the meantime stays. Rendering a row waits only on its own render, so you can send other rows while it runs; the line queues them.

Rewrite has the writer change one prompt. Give it a quick nudge (*shorter*, *different pose*, *more detail*, *change the element*) or say what you want in your own words. It works in two ways. **new variation** writes a fresh prompt, with the writer seeing the others so it does not repeat them. **edit this one** changes only what you ask for: you see the prompt with the changed words marked, you can keep asking, and **use this** puts the result on the row. Either way the row keeps the old text, and **keep old** brings it back.

A prompt of your own or from the saved prompts also has **write variations of this one**.

Refine improves a prompt by looking at what it renders. Say what you want, and each round renders the prompt, describes the render and improves the prompt from the difference. Before the first round, the left of the panel shows the prompt you start from and what a round does; after it, the rounds sit at the top of the left, and a click on one shows it. What you want and how a round runs are in the column on the right. You run rounds one at a time, or pick how many to run by themselves (up to 5) and press **auto-run** beside that number; the column also sets the images per round, the seed and the describe pipeline. Refine only proposes: **use round N** puts that round's prompt on the row, and the old one stays for **keep old**. You can compare the rounds in a table, and you can have it match a reference picture instead of a description.

A refine loop goes on while you work elsewhere in the app. A round cut off by a restart comes back as interrupted, to resume without rendering again or to discard. Refine does not apply to songs, since nothing describes a track.

A prompt sent here from the assets, by **more like this** or by a variant opened in generate, is added after the rows you have as one of your own, and a message says so. One from **more like this** is marked **from assets**, with its seed and the pipeline that made it beside the mark. When the tab's pipeline starts from a picture, the row carries the picture, and the message has a **render it** button for about 15 seconds. After that you render the row as any other.

## Saved prompts

Saved prompts are the game's own library of prompts worth keeping, apart from any one batch. A prompt goes there with **add to saved prompts** on its row or in the selection bar, or, for the whole batch at once, with **add all to saved prompts** under **⋯** in the list's head. Once some rows are culled, that entry reads **add kept to saved prompts** and saves only the rows you kept.

In the head, **saved prompts** opens a drawer with the game's saved prompts and its styles. Search them and put the ones you want into the batch. Each saved prompt shows the newest kept picture made with the same text, if there is one, its text and its tags. A style is a clause kept by name, such as a look or a rule: applying it adds its line to the end of a prompt.

The prompts place on the rail shows the same library as a full page: the saved prompts as a list beside the one you picked. There you can:

- edit a prompt's text in place. An edit keeps the earlier text as a version, and the versions are listed with what changed and a way to restore one.
- ask the writer for a change while you edit, with **ask the writer** under the box, in the same way as a row's **edit this one**.
- give it tags.
- see its variations, the prompts written from it, nested under it.
- search, and save a search by name. Plain words must all appear in the prompt, its label or a tag; `tag:idle` and `label:` narrow it, `-tag:old` leaves things out, and quotes hold a phrase together.
- bring prompts over from another game with **copy from another game…**: pick the game, tick its prompts (or **tick all**), and they are saved here. One this game already has is not saved twice, and the message says how many were copied and how many were already here. The right side shows the prompt you point at in full and the ones ticked so far. While this is your only game, the button is off and says **no other game yet**.

Removing a saved prompt, a style or a saved search asks first. A removed prompt takes its earlier versions with it; its variations stay as prompts of their own.

## Songs

For a music pipeline, a prompt is a song's caption, the short description of how it should sound, and its lyrics travel with it wherever the prompt goes. The choice **what the writer is given** picks what you hand over: an idea, **my lyrics** (kept word for word) or **instrumental**.

A song's row shows the caption on one line, then its sections and how many lines are sung. Editing a song opens **caption** and **lyrics** tabs, and a strip of section names puts a section mark on its own line where the cursor is.

## Your own target models

Each target model is a *forge*: the rules the writer follows to word a prompt for one generator. Three come with Smidja Studio, and you can add your own for a generator it does not know yet, such as FLUX or SDXL.

A forge is a Markdown file (`.md`). It starts with a short head between two `+++` lines that names it, and the rules follow in plain words:

```markdown
+++
id = "flux"
name = "FLUX.1"
description = "one paragraph per prompt"
kind = "image"
+++
# FLUX.1

Write each prompt as one paragraph of 40 to 80 words ...
```

The `id` is a short name of lower-case letters, digits and dashes. The `kind` is `image`, `video` or `song`; a song forge writes a caption and lyrics, as the music writer does. Write only how a prompt should be worded: the shape of the writer's answer is fixed and cannot be changed by a forge. The rules may run to 32 KB.

To add one, open **settings › LLM**. Under **writes prompts for**, **forges** lists every forge, yours with an *imported* mark. Press **import forge…** and choose the file. Smidja Studio reads it first and shows its id, name, kind and rules; **add forge** keeps it, **cancel** leaves it out. A file that is not a forge says why, for example when the head is missing or the kind is not one of the three. A skill's SKILL.md is not a forge, even though it is Markdown too.

From then on the forge is a target model in the writer and in **writes prompts for**, in every game. **remove…** on its row takes it away again; if it was your default, the default goes back to Qwen image. The three that come with Smidja Studio cannot be removed. To change a forge of your own, remove it and import the changed file.

## Moving prompts elsewhere

In the selection bar, **copy to tab** puts the selected prompts after the prompts of another generate tab, or into **a new tab with these prompts…**, which opens on its pipeline step. The menu says what each tab's pipeline will want of them, such as a start picture or lyrics. The prompts stay in this tab too.

Under **⋯** in the list's head, **download prompts.json** saves the batch as a file for the command-line tools [prompt-forge](tool-prompt-forge.md) and [comfy-batch](tool-comfy-batch.md).

## Keys

- **↑** and **↓** move from row to row.
- **X** selects the row.
- **Enter** edits it.
- **R** renders it.
- **D** deletes it and moves on to the next; the message at the top offers **undo**.
- **Esc** clears the selection, then leaves the row.

You can change these in settings › keys.
