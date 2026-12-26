# Log

The log is a record of what the app did, step by step. It opens as a dock along the bottom of the window, like a terminal, and stays there in every place while you work.

History tells you what a game made: this render, that sheet. The log tells you how it went: each save, each request to ComfyUI and to the language model (the LLM), each render running in the background, with how long it took and how it ended. You come here when something failed and you want to know why, when you wonder what the board's chat actually did, or when you want to see how many tokens the models have used and roughly what that cost.

The log records every change you make, every call to ComfyUI and the LLM, background renders and recipe runs, and the app's own warnings and errors. Simply looking at things is not recorded. Entries are kept for 30 days.

## Turning it on

The log's button is hidden until you ask for it. Open settings, go to **log**, and turn on **log button in the title bar**. A **log** button then appears in the title bar, after history. Click it to open the dock, and again to close it.

The record is kept whether the button is shown or not, so when you turn it on after a problem, the problem is already there to read.

While the dock is closed, the button shows a red count of the errors written since you last looked. Opening the dock clears the count.

## The dock

The dock has three tabs: **trail** is everything that happened, **sessions** is what the board's chat and outside agents did, and **usage** is the tokens the models used. It opens on the tab you last used.

At the right of its bar the dock shows today's tokens, such as *12.3k in · 4.1k out tokens today*; click that to go to **usage**. Tokens are the units a language model counts text in, and what hosted models charge by. Beside it are buttons to collapse the dock and to close it.

Drag the dock's top edge to make it taller or shorter. Collapsed, it is a single line with the newest entry and the number of warnings and errors; click the line to open it again.

**this game** / **all** chooses whether you see only the open game or every game. It is one choice for all three tabs.

### Trail

The trail lists entries as they happen, one per row: the time, the level, the source, the action, what it acted on, how it ended, and how long it took. A warning is tinted amber and an error red.

New entries arrive at the bottom and the list follows them; the bar says *live*. To read without the list moving under you, scroll up or press **hold**. A small **N new** pill counts what arrives meanwhile, and a click on it, or **follow**, catches up again. Scroll to the top to load older entries.

To find something, narrow the list with the bar:

- The level: **all**, **warn** (warnings and errors) or **error**.
- The source, as chips you switch on and off: **request** (a change you made in the app), **comfy** (a call to ComfyUI), **llm** (a call to a language model), **job** (a render, a refine step or a recipe run in the background) and **server** (the app's own warnings and errors).
- The search box, which looks in the action, the target, the error and the ids.

Click a row to unfold its details: the game, the ids of the request and the job it belonged to, and what was sent, with anything that looks like a password or key blanked out. A call to a language model shows the model and its tokens in and out. A failure shows the error, and the technical trace when there is one. **copy** copies the details, which is useful when you report a problem. **all of …** narrows the trail to everything that belonged to the same request or the same job, so you can follow one action from start to end.

When nothing has been logged for the open game, the trail says so and offers **show all games**. When your filters hide everything, **clear the filters** brings the list back.

### Sessions

A session is one stretch of work by an assistant. A board's chat is one session from its first message until the chat is cleared. An [outside agent](app-agents.md) that works in the app through MCP (a way for other AI programs to use the app's tools) is one session until it has been idle for 30 minutes. The commands you run [from a terminal](app-terminal.md) are one session in the same way, named *smidjactl*, and are listed under **agents**.

Each row shows when the session was last active, its first line (or the agent's name), the board and the model, and then how many turns it took, how many calls it made, its tokens in and out, and about what it cost. Narrow the list to **chats** or **agents**, to this game or all, or search it.

Click a row to unfold its turns. A turn is one message of yours and everything the assistant did in answer. Each turn shows what was said, the calls it made, how long it took and how it ended: *done*, *stopped*, *call limit*, *failed* or *refused*. Click a turn's time to jump to the **trail** tab, narrowed to that turn's entries.

Under the turns are three buttons.

- **each turn's calls and transcript…** opens every turn in full: its facts, each call with what was passed to it, the reply, and the word-for-word transcript of the conversation with the model.
- **open the board →** goes to the chat's board, for a chat of the open game.
- **remove…** forgets the session. Its turns and calls go; the trail's entries and the board itself stay as they are.

If you would rather not keep conversations word for word, turn off **keep what agents said** in settings › log. From then on a turn keeps only its line, its calls and its tokens. Transcripts already kept stay until their session is 30 days old.

### Usage

Usage adds up the tokens every model used, and estimates the cost.

Three tiles show the tokens in and out for **today**, **7 days** and **30 days**, with the cost under them where it is known. A tile is also a button: click one and the table below counts that period.

A calendar shows the tokens sent in on each day. Click a day to see only that day in the table. Click the day again, or **all N days**, to go back to the whole period.

The table lists the period's calls, tokens in and out, cached tokens, web searches and cost. **group by** splits it by **model**, **use** (what the call was for, such as the board's chat), **game** or **provider**. A bar above the table shows the same split at a glance, and each row is marked with its colour in the bar.

The cost is an estimate from a built-in price list. Some calls have no price: those to a local model, to a model the price list does not know, and calls made before the app began keeping costs. The table says how many such calls there are.
