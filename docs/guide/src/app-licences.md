# Models and licences

Smidja Studio is free and open source, but the models it drives are not part of it. Each model comes with its own licence, written by whoever published it, and that licence decides what you may do with the pictures, clips and sounds it makes. This page groups the models the starter pipelines use, and others you are likely to try, by what their licence lets a small studio do. It ends with what to check before you sell a game.

> **This is a summary to help you choose, not legal advice.** The licences were read on 21 November 2026, and licences change. Before you sell anything, open the licence of each model you used and read it yourself.

## What the app ships, and what you download

The app does not include any model. You download the models into your own ComfyUI, and the app only asks ComfyUI to run them. So the app's own licence never limits what you make. A model's licence binds you, the person who downloaded it and uses what it makes.

A free tool does not make the game free of the rules. Selling a game on Steam or itch.io is commercial use of every picture and sound in it. A model whose licence allows only research or non-commercial use cannot be used for that game's art, however you made the game.

## Free to use in games you sell

These are under Apache 2.0 or MIT. You may use what they make in any game, sold or free, in any country, with no fee and no credit required.

| Model                                                       | Used for                                           | Licence    |
| ----------------------------------------------------------- | -------------------------------------------------- | ---------- |
| Qwen-Image 2512, Qwen-Image-Edit 2511, Qwen-Image-Layered   | pictures, edits, a picture split into layers       | Apache 2.0 |
| Z-Image Turbo                                               | fast pictures, good for sketching ideas            | Apache 2.0 |
| FLUX.2 klein 4B                                             | fast pictures and edits                            | Apache 2.0 |
| Wan 2.2                                                     | animation from a picture and a reference clip      | Apache 2.0 |
| Qwen3-VL                                                    | describing a picture in words                      | Apache 2.0 |
| BiRefNet                                                    | cutting out the background                         | MIT        |
| TRELLIS.2                                                   | a 3D model from a picture                          | MIT        |
| ACE-Step 1.5                                                | music                                              | MIT        |
| Kokoro                                                      | voices                                             | Apache 2.0 |

## Free, with a condition

| Model                      | Used for      | Licence                     | The condition                                                                    |
| -------------------------- | ------------- | --------------------------- | -------------------------------------------------------------------------------- |
| MiniMax Music 3            | music         | MiniMax community licence   | show the name *MiniMax-Music3* in your credits; above US$20M a year, ask MiniMax |
| Stable Audio               | sound effects | Stability community licence | free while your studio makes under US$1M a year                                  |
| LTX-2                      | video clips   | LTX-2 community licence     | free while your studio makes under US$10M a year                                 |

## Not for games you sell

These allow research, testing or personal use only. Try ideas with them if you like, then redo the art with a model from the first group before it goes into a game you sell.

| Model                       | Used for           | Licence                       |
| --------------------------- | ------------------ | ----------------------------- |
| Qwen-Image 2.1              | pictures and edits | Qwen research licence         |
| FLUX.2 klein 9B, FLUX.2 dev | pictures           | FLUX non-commercial licence   |
| Krea 2                      | pictures           | non-commercial                |
| RMBG-2.0                    | cutting out        | non-commercial                |
| MMAudio, F5-TTS, XTTS v2    | sound and voices   | non-commercial                |

The **image** starter pipeline uses Qwen-Image 2.1, so what it makes belongs in this group.

A LoRA, a small add-on that teaches a model a style or a character, follows the licence of the model it was made for, whatever its own page says.

## Not licensed in the EU

| Model                        | Used for     | Licence                           | Outside the EU                                                               |
| ---------------------------- | ------------ | --------------------------------- | ---------------------------------------------------------------------------- |
| MiniMax H3                   | video clips  | MiniMax H3 community licence      | free under US$20M a year; it also leaves out the US, the UK and South Korea  |
| HunyuanVideo, Hunyuan3D      | video, 3D    | Tencent Hunyuan community licence | free; it also leaves out the UK and South Korea                              |

The **video** starter pipeline uses MiniMax H3.

Where a licence leaves your country out, it gives you no rights there at all, even for a game you give away. This is the publisher's choice, not a rule against open models: everything in the first group is open and applies in the EU like anywhere else. A few publishers leave the EU out, most likely to avoid the duties the EU's AI Act gives anyone who offers a model there.

Tell the app where your studio is in settings › **appearance**, under **where your studio is**. It starts on **in the EU**.

## Before you sell a game

1. Open **game › licences**. It lists the files the game export put in your game's folder that came from a model in the last three groups, or from a model the app does not know. See [Game](app-game.md).
2. Redo those with a model from the first group, or get the publisher's commercial licence.
3. Copy the credits the tab gives you into your game's credits.
4. On Steam, copy the tab's AI disclosure into the store's form. Steam asks about pictures and sounds made by AI that players see or hear.
