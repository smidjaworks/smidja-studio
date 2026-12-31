# Generate

Generate is where prompts become renders. The rendering itself is done by ComfyUI, the program that runs the image, video and music models on your machine; the app sends it the work and collects what comes back. You come here once you know what you want to make: you choose how it is rendered, you get the prompts ready, and you start the run and watch the results come in.

The place has three steps, shown across its top. On the **pipeline** step you choose the pipeline, which is the ComfyUI workflow every render of the run goes through. On the **prompts** step you write and tidy the prompts; that step has a page of its own, [Prompts](app-prompts.md). On the **render** step you set the size, the seed and the rest, and start the run.

A render can be a picture, a video clip or an audio track, depending on the pipeline. All three are kept and shown in the same way. A picture or a clip can go on to become frames for the frame places; a track cannot.

To see it done, watch [Make the character](guide.md#make-the-character) in the guide.

## Tabs

A tab is one run setup. It has its own name, its own pipeline, its own prompts and its own settings, and all three steps show the tab you are on. Use several tabs when you work on several things side by side, for example a character in one tab and its walk clip in another. Tabs are not tied to pipelines: two tabs can use the same one.

![generate on its prompts step: one tab along the top, the steps pipeline, prompts and render under it, the box that writes variation prompts with its rules, and the head of the tab's list of four prompts](../figures/place-generate.png)

A new tab is called *tab 2*, *tab 3* and so on until you rename it. Double-click a tab, or choose **rename…** on its right-click menu, to give it a name of up to 40 characters. Beside the name a tab shows its pipeline's model and what it does (*no pipeline yet* before you choose one) and how many prompts it holds. While its renders run, it shows a ring with how many are done.

**+ new tab** opens a menu with these choices:

- **duplicate** copies the tab you are on: its pipeline, its settings and its prompts.
- **blank** starts an empty tab and opens it on the pipeline step, which asks you for a pipeline at once.
- A pipeline from the list starts a tab with that pipeline and opens it on the prompts step. The pipelines your open tabs use come first, then a few others.
- **every pipeline…** opens the full list of pipelines to choose from.
- A closed tab can be reopened. The last eight you closed are kept.

**×** on a tab, or **close** on its right-click menu, closes it. Its files and its renders stay, and the renders remain in the assets. You cannot close the last tab, or a tab that still has renders waiting.

The right-click menu can also close several at once: **close the others**, **close those to the left**, **close those to the right** and **close all**, which leaves you a new blank tab. Tabs with renders still in the line stay open. If you close more than eight at once, the app asks first, because only the last eight can be reopened.

All tabs share one render line: the queue of renders waiting for ComfyUI, which takes them one after another whichever tab they came from. The end of the tab strip says how many renders are in the line. The render step shows only its own tab's renders. When another tab has renders in the line, a bar titled **also in the line** names them, and a click on one opens its tab.

## Pipeline step

Here you choose the pipeline the tab renders with. The list holds the pipelines of this game, the ones shared by every game, and the starter pipelines that come with the app: Qwen-Image 2.1 for editing pictures from reference images, MiniMax H3 for turning a picture into a video with sound, and MiniMax Music 3, ACE-Step 1.5 and YuE2 for songs. The one in use comes first and the rest are grouped by kind: image, video and audio. A filter over the list narrows it by name, model or kind.

Each row is titled by the model and the task, for example *qwen image 2.1 · image to image*, with the workflow's file name under it. It says what the pipeline needs, such as a picture to start from, and whether your ComfyUI can run it: a pipeline whose nodes or model files ComfyUI does not have says which are missing. A badge says where the pipeline is kept.

Once you have chosen, a card under the pipeline says what becomes of what it makes. For a music pipeline the card also says that it takes a caption and lyrics, how long a track can be and how it decodes the audio.

For a workflow of your own the card also says where your words go: **the prompt goes to** and, for music, **the lyrics go to**. The app finds both by itself. If it picked the wrong one, or says it found none, choose the right input from the list. If you give one of them the input the other has, the two swap. The choice is kept for that pipeline, and *find it by itself* takes it back.

If the card says the workflow has no sampler the app knows, it cannot be rendered here, and there is nothing to choose. The app needs one of ComfyUI's own sampler nodes, which the message names.

Bringing in a workflow of your own, copying one between this game and all games, and removing one are done on the [game place](app-game.md)'s pipelines tab. **manage pipelines…** in the list takes you there.

While ComfyUI does not answer, a warning band above the render bar says *ComfyUI is not reachable*, with **ComfyUI settings…** and **check again**. The bar does not say *ready*, and the render button stays off until ComfyUI answers, so nothing waits on a program that is not running. The same band, in a thinner one-line form, appears wherever else something is rendered or described (editing frames with a pipeline, changing a view, making moves, describing a portrait, checking likeness, rendering from the prompts list), and their render buttons are off too. Over a pipeline's optional parameters it says the fields show the saved values, since ComfyUI could not be asked for its own.

### Where a pipeline runs

If you have saved more than one ComfyUI, say one on your own computer and Comfy Cloud, each pipeline can have its own. The card on this step then has a **runs on** list. It starts at *in use*, which means the pipeline goes wherever the switch in settings points. Pick another ComfyUI and every render of that pipeline goes there from then on, in this tab and in any other, while the rest of your pipelines stay where they were. That way a heavy video pipeline can run in the cloud and your pictures at home.

A dot beside each name shows whether that ComfyUI answers. You can set the same thing for all your pipelines at once on the [game place](app-game.md)'s pipelines tab. With a single ComfyUI saved there is nothing to choose, so none of this is shown. You add another in settings › **ComfyUI** ([Settings](app-shell.md#settings)).

## Render step

The page is one column. What every render needs is always on screen in one card at the top. Everything else is folded under it, each fold reduced to one line that says what it is set to.

The card starts with the pipeline's name and kind. **change in pipeline →** takes you back to the pipeline step.

### Pictures the pipeline starts from

Some pipelines start from a picture instead of from words alone, for example a pipeline that edits a picture or one that turns a picture into a clip. For such a pipeline the card shows a field for each picture it reads, named as the workflow names that picture. A pipeline that starts from nothing shows none.

You can give one picture for every prompt, or **one per prompt**. With one per prompt, the prompts are listed as rows and each row takes a picture: select a row and press **choose prompt N's picture…**, and the selection moves on to the next empty row. What you chose in one mode is kept if you switch to the other and back. A clip prompt that was written from a picture on the prompts step already has that picture on its row.

A picture can be a render, a picture from the assets, or a file from disk. You can also drop a file onto the field or paste one anywhere on the page. Dropping several files on a row fills that row and the empty rows after it; any left over are not used, and a line lets you undo the drop. A file from disk is copied into the game, so the render still finds it later; it can be at most 64 MB. **add to assets** keeps such a file in the assets as well.

A field the render still needs is drawn in amber and says *needed to render*.

### Picture to edit and references

An edit pipeline that can take several pictures (Qwen-Image 2.1 edit) works on one picture and can look at others beside it. It asks only for the **picture to edit**. A hint line says how many more it takes, and **+ add a reference picture** adds a reference field. The field is named by the picture's place in the prompt, *image 2* and so on, so you can refer to it in your words. **take out** removes the field again and forgets its picture.

Without a reference the render uses only the picture to edit.

### Character

The **character** select on the card lets you pick a character from the catalog. While **add description** beside it is lit, the character's description is put before every prompt, so you do not have to repeat who it is. When the pipeline starts from a picture, the character's reference pictures become the source pictures, unless you chose a picture by hand, which wins. They fill the picture to edit, never a reference field. The choice is remembered for the game.

### Size, seed and count

One row holds what most renders need:

- **images per prompt** is how many renders each prompt gets, up to 64.
- **size** is the picture's width and height.
- **seed** is the number a render's random starting point is made from. The same seed with the same prompt and settings gives the same picture, which is what lets you repeat a run or change one thing at a time. The dice picks a random seed.
- **seed strategy** and **seed scope** say how the seed changes during the run. They are described under *Seeds* below.
- **background** is the colour asked for behind the subject. It is described under *Background colour* below.

A video pipeline adds the clip's own settings: its size as an aspect ratio and megapixels, its length and its steps. The frame rate is shown but not set here; it is the workflow's.

A music pipeline adds a length cap and a **tiled decode** switch instead. With most of them the model sets each song's length from its lyrics, so the cap is only an upper limit: **fit the lyrics** allows the longest the model can make, or you can choose a shorter cap. Some workflows, such as ACE-Step's, make a song exactly as long as they are told; there the length you choose is the length you get, and *fit the lyrics* is not offered. Tiled decode uses less memory on long songs. A music pipeline hides the size, the palette and the seed scope, since each track gets its own seed.

### The folds

Three folds sit under the card: **palette**, **sweep** and **optional parameters**. A fold's line turns blue when it is not at its default, so you can see at a glance what you changed. Each fold has a pin; a pinned fold stays open. Which folds are open and pinned is remembered, for every game.

**Optional parameters** starts with the ones most people change: the steps, the sampler and the negative prompt. A workflow usually holds many more, such as a song's tempo and key. **add a parameter…** lists them all, with a search; choose one and it joins the fold. It stays there the next time you use that pipeline, until its × puts it away. A parameter you changed has its name in blue, and the arrow beside it takes it back to the value saved in the workflow.

**Palette** is for image pipelines and is off until you turn it on. While it is off it changes nothing. It is described under *Palette* below.

**Sweep** renders the same prompts with the same seeds over several values of one or two numeric settings, such as cfg at 3, 5 and 7, so you can compare what the setting does. Each setting takes up to 8 values and the run up to 48 combinations. Every combination is an ordinary render in the line, marked with its values. The seed cannot be swept, and a random seed strategy is treated as increment during a sweep so the combinations stay comparable.

**Optional parameters** are the workflow's own settings: steps, cfg, sampler, negative prompt and whatever else it offers. Left alone, the workflow's saved values are used. Only the ones you change are sent. A text you empty, such as the negative prompt, is sent empty; a number left empty goes as the workflow has it.

### Starting the run

The bar at the foot says how many renders the run makes (prompts times images per prompt) and guesses how long it takes, from how long earlier renders took. Its button says what it will render, for example *render 8 clips*.

When something is in the way, such as a missing picture, the bar says what in an amber pill. Press the pill and the page goes to it: it scrolls to the empty field, or opens the palette fold.

A **?** after a setting says in a sentence or two what it does, and **read more in the guide →** opens this guide beside the page, at its section below.

### Rendering somewhere else this time

With more than one ComfyUI saved, a small **runs on** list sits beside the render button. It shows where this tab's renders are about to go: where the pipeline runs, unless you pick another. Pick one to send this tab's next renders there, for instance to try a clip in the cloud before you move the whole pipeline over. The tab remembers it until you pick the pipeline's own ComfyUI again or change the pipeline.

If the ComfyUI your renders would go to does not answer, the band above the bar names it, and **render on …** sends them to another one that does. Renders already in the line stay with the ComfyUI they were asked for. The exception is a render that was simply sent to the one in use: if you switch to another ComfyUI in settings while it waits, it goes to that one.

Refining a prompt and the dialogs that edit pictures always go where their pipeline runs, whatever this list says.

### Seeds

#### Seed strategy

> help: How the seed changes from one image to the next: increment adds one, fixed keeps it, random draws a new one.

Each strategy starts from the seed you set on the row. With **increment** the seeds are known in advance, so the whole run can be rendered again exactly. With **fixed** every render starts from the same random point, so only the words change the picture: use it to see what a change of prompt does. **random** gives the most varied results, and it can still be repeated, because the new seeds are drawn from the seed on the row.

#### Seed scope

> help: How often the seed changes: for every image, once for each prompt, or once for the whole run.

Choose **image** and every picture gets a seed of its own, so no two start alike. Choose **prompt** and each prompt gets one seed; its pictures then differ only where the pipeline makes several at once. With **batch** the whole run shares a single seed, so every prompt starts from the same noise, which is handy when you want to see what the words alone change.

A music pipeline has no seed scope: each track gets its own seed.

### Background colour

> help: The colour asked for behind the subject, so it is easy to remove afterwards. A prompt that names its own background keeps it.

A sprite needs its background removed, and that works best when the background is a colour the character does not wear. So the app asks for **magenta** unless you say otherwise. You can choose **green** or **white**, or **another colour…** of your own: a purple wizard is better off on green. **Leave it to the prompt** asks for nothing, which is what you want for a landscape, a tile or anything else that is not a cut-out.

You never have to write the background into the prompt, and the prompt you see stays as you wrote it. If you do write one, such as *in a dark forest background*, your words win and the colour is not added; the setting then says so.

The choice belongs to the tab. To change what every new render starts from, set **background colour for sprites** in settings › **ComfyUI**. The same choice is in the bar and the dialogs that edit a picture, where it can also be **keep its background**.

An image model does its best but does not always obey. A picture whose background came out in another colour says *other bg* on its tile in the assets. A strong colour can also tint soft edges; try another colour if you see it.

### Palette

A palette is a short list of colours a render should keep to, up to 16. Turn it on with **use a palette**, then fill it in one of three ways: add colours by hand, take them from a picture with **from an image**, or pick a saved palette.

**from an image** takes five colours from a picture, the most important first. The choice beside it decides which five. **keep accents**, the default, keeps small bright colours such as eyes or a gem among them. **fold them** gives the five colours that cover most of the picture.

The **saved palettes** menu lists the palettes kept for every game, each by name with its colour count. Picking one fills the colours and turns the palette on; if it holds more than 16, the first 16 are taken and a message says so. **save these colours…** keeps the colours shown as a saved palette under a name you give; a name another palette already has is refused. **import palette…** takes a `.json` file written by the [palette-extractor](tool-palette-extractor.md) tool and uses it.

Then choose where the colours go. There are three ways, and any of them can be on together. They differ in how strictly the result follows the colours: the first two ask the model, which may follow them loosely. The third is exact.

#### Write it into the prompt

> help: Adds the colours to the end of every prompt as words. It works with every pipeline; a model may follow it loosely.

The words read *colour palette: grey (#808080), …*: each colour by its nearest everyday name and its code. This is on by default once the palette is on.

#### Send it as a picture

> help: Sends a strip of the colours as the picture the pipeline reads. Only a pipeline with a source picture titled “palette” takes it.

With any other pipeline the tick is off and says so. A pipeline that does take it has no field for that picture on the page, since the palette fills it, and it cannot render until the palette is on, has colours, and this is ticked.

#### Snap the results to the palette

> help: After the render, every pixel moves to its nearest palette colour: exact colours, at the cost of smooth shading. The render as it was is kept beside it.

Use it when the colours must be exactly these, as in pixel art. Because the original is kept, nothing is lost by trying it.

## While it runs

Once the run starts, the page lists every render under **this run**. Each one shows its progress, from waiting through the steps of the render, and then its thumbnail, or the error if it failed. The count uses the pipeline's word: *image 2 / 3*, *clip 2 / 3* or *track 2 / 3*.

While a run is going you can:

- star a result you like,
- render a failed one again,
- stop the run now, which interrupts the render ComfyUI is on, or stop after the current one, which lets it finish and sends no more,
- pause and resume the whole line, or pause, resume or stop a single prompt while the others go on.

The renders wait for review in the [Assets](app-assets.md). **review N →** beside *this run* opens the review of just this run's renders; when none of them wait any more it reads **review in assets →** and shows the tab's.

In the assets, **more like this** on a picture, a clip or a track puts its prompt back on the prompts step of the pipeline that made it, to render again from there: in a tab already on that pipeline, or a new one. The tab takes its settings as well, all but the seed. When the pipeline starts from a picture, the picture goes along as the row's source; a clip brings the picture it started from.

### When a run is interrupted

Renders run in the background, not in the page you look at, so reloading it loses nothing.

If the app itself is restarted while renders wait, nothing starts by itself afterwards. The line opens paused, and a render that was cut off says *cut off by a restart* and keeps the pictures it had made. **resume** continues with exactly the renders still to make. A tab with such a render cannot be closed until it is resumed or taken off the line.

If ComfyUI drops out for a moment in the middle of a render, the render waits and says it waits for ComfyUI, then carries on when ComfyUI answers again. If ComfyUI stays silent for 10 minutes, the render is held in the same way as after a restart and the line pauses, with a note saying how many renders are still to make. Start ComfyUI again and resume, or clear the line. A render cancelled inside ComfyUI's own window shows as aborted.

A few other jobs take their turn in the same line because they also use ComfyUI: describing a picture, and splitting a picture into layers. Asked while renders wait, they say their place in line and run when it comes.

## Setting up ComfyUI

The app brings its starter pipelines, but not the models they run: those you download into your own ComfyUI. The starters use only nodes that come with ComfyUI itself, so no custom nodes are needed. Keep ComfyUI up to date, though, since these nodes are recent: when a starter says a node is missing, updating ComfyUI is the fix. When it says a model file is missing, put the file in the folder named below, inside ComfyUI's `models` folder, and press **check again**.

| starter                           | what it does                                | model files and their folders                                                                                                                                                                                                                      |
|-----------------------------------|---------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Qwen-Image 2.1, image to image    | edits a picture from one or two references  | `diffusion_models/qwen_image_2.1_int8_convrot.safetensors`, `text_encoders/qwen3vl_8b_int8_convrot.safetensors`, `text_encoders/qwen3.5_9b_qwen_image_2.1_pe_i2i.int8_convrot.safetensors`, `vae/qwen_image_2.1_vae_bf16.safetensors`              |
| MiniMax H3, image to video        | turns a picture into a clip with sound      | `diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors`, `text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`, `vae/minimax_h3_video_vae_fp16.safetensors`, `vae/minimax_h3_audio_vae_fp32.safetensors`                         |
| MiniMax Music 3, text to song     | writes a song from a caption and lyrics     | `diffusion_models/minimax_music3_dit_fp16.safetensors`, `text_encoders/minimax_music3_text_encoder_pruned_int8_convrot.safetensors`, `vae/minimax_music3_dav.safetensors`                                                                           |
| ACE-Step 1.5, text to song        | writes a song from a caption and lyrics     | `checkpoints/ace_step_1.5_turbo_aio.safetensors`                                                                                                                                                                                                   |
| YuE2, text to song                | writes a song from a style and lyrics       | `checkpoints/yue2_3b_int8_convrot.safetensors`                                                                                                                                                                                                     |
| Qwen3-VL 4B, describe a picture   | describes a picture in words                | `text_encoders/qwen3vl_4b_fp8_scaled.safetensors`                                                                                                                                                                                                  |

The file names are the ones ComfyUI's own templates for these models use, so opening the matching template in ComfyUI (**Workflow › Browse Templates**) is the easiest way to find each file's download. The starters themselves come from there too: they are Comfy Org's [workflow templates](https://github.com/Comfy-Org/workflow_templates), shared under the MIT licence.

A few things to know before you start:

- **Your graphics card.** These are large models. The H3 video starter's text encoder is stored in a format (`nvfp4`) that only recent NVIDIA cards run, the RTX 50 series. On an older card, use a video workflow of your own built for it.
- **A first picture from nothing.** The image starter edits pictures you give it, so a brand new game, with no pictures yet, needs an image workflow that starts from a prompt alone. Make one in ComfyUI (its templates have several), save it, and import it on the [game place](app-game.md)'s pipelines tab.
- **Licences.** Some of these models limit what you may do with what they make: one is for research only, one is not offered in the EU, one asks for a credit, one asks a company to buy a licence. Read [Models and licences](app-licences.md) before you use their output in a game you sell.
