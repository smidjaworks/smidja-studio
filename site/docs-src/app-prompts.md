# Prompts

The LLM writes a batch of prompts from an anchor, a picture or an idea. You edit and cull them, and generate renders what is left. The prompts follow the pipeline: words for an image, a start picture for an image-to-video clip, lyrics and a caption for music.

## Writing a batch

- Set the anchor, how many, the target model, and optional axes and rules.
- Choose what happens to an existing batch: add to it, refill the culled ones, or replace all (which can be undone for 30 seconds).
- Type or paste your own prompts. A pasted list is split by line, blank line or numbering.
- **A prompt matrix**: choices in braces, `chibi {fire|ice} {fox|wolf} mage`, add a prompt for every combination (here four), each labelled and tagged with the words it took. The count and the first prompts show before anything is added; more than 64 asks you to tick that you want them all. `\{` writes a brace.
- **From an image**: pick a picture and the LLM describes it. Tick the lines to add to the anchor or the rules.
- **Clip prompts**: pick renders or pictures, and each becomes a clip prompt that starts from that picture.

## Each row

- Edit the text in place, copy it, save it to the library, keep or cull it.
- **Rewrite**: a nudge (shorter, different pose, more detail) or your own words. **Edit this one** shows only what changed before you use it. The old text stays for undo.
- **Refine**: render, describe and improve in rounds (up to 5 automatic ones) until the render matches what you asked for, or a reference picture.

## The library

- A drawer of the game's saved prompts and styles. Search them and add them to the batch. A style adds one more clause to a prompt.
- The prompts place on the rail shows the library as a full page. Each prompt has tags, its versions with a diff and restore, and its variations. You can save searches and copy prompts from another game.

## Other

- **Copy to tab** puts the kept prompts into another generate tab, or a new one.
- **Export** downloads `prompts.json` for the `forge-prompts` and `batch-comfy` tools.
- For music, a prompt is a song's caption and its lyrics travel with it.
