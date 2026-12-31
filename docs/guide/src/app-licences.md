# Models and licences

Smidja Studio is free and open source, but the models it drives are not part of it. Each model comes with its own licence, written by whoever published it, and that licence decides what you may do with the pictures, clips and sounds it makes. This page groups the models the starter pipelines use, and others known to work, by what their licence lets a small studio do. It ends with what to check before you sell a game.

> **This is a summary to help you choose, not legal advice.** The licences were read on 21 November 2026, and licences change. Before you sell anything, open the licence of each model you used and read it yourself.

## Supported models, and any other

A model marked **(supported)** below is one a starter pipeline runs: the app ships that pipeline, fits its prompts to the model, and its tests run it. You are not limited to those. Any pipeline you export from ComfyUI runs in the app, whatever model it loads, and game › licences still reads its licence when the model is one listed here. The same list is in the app, in settings › **models**, with the verdict for where your studio is.

Each row links the model's own page and the text of its licence. Read the licence there before you sell.

## What the app ships, and what you download

The starter pipelines are Comfy Org's [workflow templates](https://github.com/Comfy-Org/workflow_templates) for ComfyUI, shared under the MIT licence. A pipeline only names its models. The app does not include any model. You download the models into your own ComfyUI, and the app only asks ComfyUI to run them. So the app's own licence never limits what you make. A model's licence binds you, the person who downloaded it and uses what it makes.

A free tool does not make the game free of the rules. Selling a game on Steam or itch.io is commercial use of every picture and sound in it. A model whose licence allows only research or non-commercial use cannot be used for that game's art, however you made the game.

## Free to use in games you sell

These are under Apache 2.0 or MIT. You may use what they make in any game, sold or free, in any country, with no fee and no credit required.

<!-- models:ok -->

## Free, with a condition

<!-- models:condition -->

## Not for games you sell

These allow research, testing or personal use only. Try ideas with them if you like, then redo the art with a model from the first group before it goes into a game you sell.

<!-- models:not_commercial -->

The **image** starter pipeline uses Qwen-Image 2.1, so what it makes belongs in this group.

A LoRA, a small add-on that teaches a model a style or a character, follows the licence of the model it was made for, whatever its own page says.

## Not licensed in the EU

<!-- models:not_eu -->

The **video** starter pipeline uses MiniMax H3.

Where a licence leaves your country out, it gives you no rights there at all, even for a game you give away. This is the publisher's choice, not a rule against open models: everything in the first group is open and applies in the EU like anywhere else. A few publishers leave the EU out, most likely to avoid the duties the EU's AI Act gives anyone who offers a model there.

Tell the app where your studio is in settings › **appearance**, under **where your studio is**. It starts on **in the EU**.

## Before you sell a game

1. Open **game › licences**. It lists the files the game export put in your game's folder that came from a model in the last three groups, or from a model the app does not know. See [Game](app-game.md).
2. Redo those with a model from the first group, or get the publisher's commercial licence.
3. Copy the credits the tab gives you into your game's credits.
4. On Steam, copy the tab's AI disclosure into the store's form. Steam asks about pictures and sounds made by AI that players see or hear.
