# Voices

The voices place is where your characters get a voice, and where every line they say is recorded. You describe how somebody sounds, hear a few voices and keep the one you like. Then you write what they say and how they say it, record a few takes of each line and pick the best. Come here once you know who speaks in the game.

The voices are made on your own computer by a second program, smidja-voice, which needs a graphics card. Set it up once in settings › **voice server** (see [Shell and settings](app-shell.md)). Nothing your characters say leaves your computer.

The place is experimental and off until you turn **voices** on in settings › **features**. It stands on the [Catalog](app-catalog.md), where the characters are, so it goes when the catalog is turned off.

## The words

- A **voice** is how one character sounds. Every line of theirs is spoken in it.
- A **line** is something a character says. It is either a row of a dialog in your [Story](app-story.md), or a **named line**: something said outside a dialog, such as a cry or a greeting, which your game calls by its name.
- A **direction** is how a line is said: an **emotion**, such as *whispering*, and an **intent**, what the speaker wants from whoever listens.
- A **take** is one recording of a line. A take that is **in use** is the one your game gets.

![the voices place: tiles counting the lines by state, two characters with their voices and lines in a table, and at the right one line with its emotion, its intent and three takes to choose from](../figures/place-voices.png)

## Giving a character a voice

Press **cast…** on a character. For one that has a voice already, open its **⋯** and choose **change the voice…**.

**describe it** makes a voice from your words. Write what matters when you listen: age, pitch, texture, pace and accent, in English. *Male, around 60, deep and gravelly, slow and weary* works better than *a wise old smith*. Under **what it says** you can give a sentence of their own to be heard in; left empty, they say one made for the purpose. Press **make 3 voices** and wait for them to come in. Play each and press **pick this** on the one you like. If they take too long, **stop** keeps those already made. If none is right, change the words and make more. Those you have stay on the list.

**built-in** has nine speakers that are ready at once. Press **hear it** and the speaker says one of your character's own lines. They take direction well, but they are not yours alone: another game may use the same one.

The foot of the dialog says what your choice comes to, for example *3 recorded lines go stale*, or that some lines wait until the voice is heard in their language. Nothing changes until you press **use**. If you regret it afterwards, click the character's name and press **back to the voice before**.

You cannot give a character the voice of a real person from a recording. That voice belongs to somebody, so describe one of your own instead.

A [variation](app-catalog.md) of a character speaks with the voice of the character it varies, until you give it one of its own.

## Writing the lines

Every row a character says in a dialog of the story is here by itself. Its words are changed in the story, and **in the script →** takes you there. How it is said can be changed in both places.

For a line outside a dialog, press **+ line** on the character and type it the way the story writes one:

`hurt_01 (in pain, wants it to stop): Agh, not the ribs again.`

First comes the name your game calls it by, then the emotion and the intent in brackets, a colon and the words. The brackets may be left out. **Enter** keeps the line and lets you type the next.

To add a whole list, open the character's **⋯** and choose **many lines at once…**. Paste one line to a row, and the right side shows how each is read. A row that cannot be added, such as one whose name is taken, says why. It stays on the left after you add the others, so you can mend it.

Click a line to open it at the right, where you change its name, its words, its emotion and its intent. Write the direction in English even when the line is in Japanese or Chinese, since that is what the voice model understands best. The language of a line is read from its letters.

Tick several lines to give them all one direction, to record them together or to remove the named ones.

## Recording

**record** in the head records every line shown that still needs it, two takes of each. A line's microphone records only that one, and so does **record** in its pane, where you choose how many takes.

Recording needs the graphics card, just as pictures do, so it waits its turn on the same line as your renders. While it runs, a card shows how far it is and has a **stop**. You can go on working, and the jobs page lists it too. The takes made before you stop are kept. If a recording fails, a yellow bar over the lines says why, and you can record the rest again.

If the voice server does not answer, a yellow bar says so and offers **start it**. You can still write, direct and pick.

## Picking the takes

A line says where it stands, and the tiles above the table count the lines in each state. Click a tile to see only those.

- **no voice**: the character has no voice yet, or has not been heard in the language of the line. Its pane says which.
- **to record**: nothing is recorded yet.
- **to pick**: there are new takes that match the line, and none of them is in use.
- **stale**: the words, the direction or the voice changed after the takes were made. They still play, but they no longer match.
- **ready**: a take is in use.

Open a line, play its takes and press **use this** on the best one. It becomes a track among your [Assets](app-assets.md). A named line can have several takes in use, and the game then plays one of them at random, so a cry heard often does not grow tiresome. A line of a dialog has one.

The app listens to each take as well. **checked** means the words are the ones you wrote. If it heard something else, it says what, and a take that no longer resembles the character's voice is marked **sounds like somebody else**. This is a hint of where to listen first, and the choice is yours.

To hear a scene as it will play, choose **by dialog** in the head and press **play** on the dialog. Its lines play in order, and the bar at the foot steps through them. A line with no take in use is passed over.

## Other languages

The voices speak English, Japanese and Chinese. A voice is heard once in each language before its lines in that language can be recorded: open the casting dialog, choose **new language**, make a few and pick one. It stays the same character in another tongue.

## What is not here yet

The recorded lines do not go into the exported game by themselves yet. Until then, the takes in use are tracks among your assets.
