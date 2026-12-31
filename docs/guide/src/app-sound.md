# Sound

The sound place holds everything that is heard in your game, in two sides. **voices** is where your characters get a voice and where every line they say is recorded. **effects** is for the sounds nobody says: a step, a sword blow, a door, rain. On both you write what you want to hear, let the app make a few takes and pick the best. Come here once you know who speaks in the game, or once your characters move and it is too quiet.

The voices and the sounds are made on your own computer by a second program, smidja-voice, which needs a graphics card. Set it up once in settings › **voice server** (see [Shell and settings](app-shell.md)). Nothing you write here leaves your computer.

Voices will be one of the main parts of the app. For now the place is experimental: it works, but expect it to change, and it is off until you turn **sound** on in settings › **features**. The effects have a switch of their own under it, **sound effects**. With both on, **voices** and **effects** stand side by side at the top of the place, each with how much it holds. It stands on the [Catalog](app-catalog.md), where the characters are, so it goes when the catalog is turned off.

Two short videos in the guide show the whole way, and they have sound, so you hear what comes out: [Give her a voice](guide.md#give-her-a-voice) finds a voice for a character, and [Make her speak](guide.md#make-her-speak) writes and records three lines in it.

## The words

- A **voice** is how one character sounds. Every line of theirs is spoken in it.
- A **line** is something a character says. It is either a row of a dialog in your [Story](app-story.md), or a **named line**: something said outside a dialog, such as a cry or a greeting, which your game calls by its name.
- A **direction** is how a line is said: an **emotion**, such as *whispering*, and an **intent**, what the speaker wants from whoever listens.
- A **take** is one recording of a line. A take that is **in use** is the one your game gets.
- A **sound** is an effect: a name, what is heard and how long it lasts. It belongs to one of your characters, or to nobody.

![the sound place: tiles counting the lines by state, two characters with their voices and lines in a table, and at the right one line with its emotion, its intent and three takes to choose from](../figures/place-sound.png)

## Giving a character a voice

Press **cast…** on a character. While nobody in the game speaks yet, press **cast a character** in the middle of the place and choose who. For one that has a voice already, open its **⋯** and choose **change the voice…**.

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

To hear a scene as it will play, choose **by dialog** in the head and press **play** on the dialog. Named lines stand together under **outside a dialog**, with a **play** of their own. The lines play in order, and the bar at the foot steps through them. A line with no take in use is passed over.

## Other languages

The voices speak English, Japanese and Chinese. A voice is heard once in each language before its lines in that language can be recorded: open the casting dialog, choose **new language**, make a few and pick one. It stays the same character in another tongue.

## Making sound effects

Switch to **effects** at the top. The list already has something in it once your [Catalog](app-catalog.md) has characters: everything they do, such as *walk* or *attack*, is there with **no sound** beside it until it gets one. The sounds that belong to nobody are at the end, under **outside a character**.

The effects need a model of their own, about 11 GB, downloaded once. If it is missing, a yellow bar gives you the command to run in the smidja-voice folder and a button that copies it. Press **check again** when it is done.

### For something a character does

Click the action. At the right, **what is heard** already has a few words, made from the action's name. You can press **make** at once, but better words make a better sound. Say what makes the noise and on what: *Sharp claws tear through wet moss, one quick swipe* works better than *a scary attack*. Write in English, and leave out who the character is, since the model does not know them.

**how long** starts as long as the animation plays. It can be from half a second to 30 seconds. A short sound takes as long to make as a long one.

### For anything else

Press **+ sound**, choose **outside a character** and type the sound in the row that opens:

`cart_wheel (2 s): A wooden cart wheel rolls over wet cobbles, creaking once.`

First comes the name your game calls it by, then its length in brackets, a colon and what is heard. The length may be left out. **Enter** keeps the sound and lets you type the next. A character can have sounds of its own this way too, such as a laugh.

### Hearing and picking

**make** makes three takes unless you choose another number, and waits its turn on the same line as your renders. Play the takes and press **use this** on the ones you like. Use several and the game plays one of them at random, so twenty steps in a row do not all sound the same. A take you never want to hear again goes away with **drop** in its **⋯**.

If you change the words or the length afterwards, the sound turns **stale**: what you have still plays, but it was made from something else. Its **⋯** can also go the other way, with **ask for it as this take was**.

### How loud it is

Sounds come out of the model as loud as they like: a door may be a whisper and a coin a shout. **how loud** evens them out. While it is empty it says how loud the takes were made, for example *−32 as made*. Press **+** to make the sound louder and **−** to make it quieter, or type a number between -40 and -6. Closer to zero is louder, and -20 is a good middle to start from.

The takes you have change at once, so play one again to hear it. Nothing is made anew and the sound does not turn stale. If you change your mind, **as made** brings the first loudness back.

A short, sharp sound such as a knock can only go so far before it would distort. The app then takes it as far as it can and tells you where it stopped.

Open **more** for the rest:

- **silence cut off** removes the quiet at both ends, so a step is heard the moment the foot lands. It is on until you turn it off.
- **loops** is for what goes on and on, such as rain or a fire. The end is blended into the start, and **play** then goes round until you pause it, so you can listen for the seam. The sound gets up to a second shorter.
- **fades in** and **fades out** take a number of seconds. A sound that loops has no fades.

### Many at once

**make** in the head makes every sound in the list that is written and still has no takes, or is stale. An action you have written nothing for is left alone.

To give several sounds the same loudness, tick them and set **how loud** at the right. Under it you see how loud each one is, the loudest first. All of them change together, and **undo** in the message that follows gives every one its own loudness back. **more** works on all of them too.

To make a few of your choice, tick them. At the right you can write the words of those that have none, and under **added to each** a sentence that goes to the end of every one, such as *Close and dry, no voice, no music.* It helps them sound like one game. Then press **make** in the bar at the foot.

To compare, choose **by action** in the head. Everybody's *attack* is then in one group, and **play** plays them one after another.

## Into the game

**export…** at the top of the place puts what you made into your game's folder. It opens the [game export](app-catalog.md#sounds-in-the-export) on the list of your sounds and lines, where you choose the engine and the folder and see what goes. Only takes that are in use go, so pick first. A line you changed after recording it stays behind until you record it again or tick it.

If your game is a Godot project, the button is **sync…** instead and opens the game's [Godot tab](app-godot.md), which writes the sounds together with everything else.
