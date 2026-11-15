# Log

A record of what happened, call by call, in a dock along the bottom of the page. The activity rail says what a game made; the log says how.

It records every change, each call to ComfyUI and the LLM, background renders, and server warnings and errors. Plain reads are not logged.

## Turning it on

It is off by default. Turn on **log button in the title bar** in settings › log. The trail is kept either way. While the dock is shut, the button counts new errors.

## The dock

The dock has three tabs: **trail** (everything that happened), **sessions** (what the board's chat and agents did) and **usage** (the tokens the models used). It opens on the tab you left it on.

### Trail

- Filter by level (all, warn, error), by source (request, comfy, llm, job, server), by this game or all, and by search.
- The bar shows today's LLM tokens in and out; click them to open usage.
- Each row has the time, level, source, action, target, status and duration. Warnings are amber and errors red.
- Click a row for details: ids, the body (secrets blanked), the error and traceback. You can copy it or filter to its request or job.
- New entries stream in. Scroll up or press **hold** to stop following; scroll to the top to load older ones.
- Drag the top edge to resize. Collapse it to a single line.

### Sessions

- A board's chat is one session until it is cleared; an agent through MCP is one until it has been idle for 30 minutes.
- Each row shows when, the first line (or the agent's name), the board and model, turns, calls, tokens and about what it cost. Filter by chats or agents, by this game or all, and by search.
- Click a row to unfold its turns: what was said, the calls made, how long it took and how it ended. Click a turn's time to see its lines in the trail.
- **each turn's calls and transcript…** opens every turn in full, with the model's transcript (unless **keep what agents said** is off in settings › log: then only the calls are kept). **open the board** goes to the chat's board; **remove…** forgets the session (the trail and the board stay).

### Usage

- Three tiles: tokens in and out (and the cost, where the model has a known price) for today, 7 days and 30 days. Click a tile to count that period in the table.
- Tokens in per day on a calendar. Click a day to see only that day in the table; **all N days** (the period's length, or **all of today**), or clicking the day again, goes back.
- A table for the period, grouped by model, use, game or provider, under a bar split the same way; each row shows its colour. Local models, models the price list does not know, and calls kept before costs were have no price; cost is an estimate.
