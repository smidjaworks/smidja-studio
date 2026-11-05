+++
id = "board.chat.written.answer"
kind = "message"
target = "writer"
title = "the board's chat: what a written call answered"
hint = "What the model reads back of a call it wrote, in place of a tool's own message."

[vars.tool]
type = "str"
sample = "add_note"

[vars.told]
type = "str"
sample = "{\"id\": \"c3\"}"
+++
$tool answered:

$told
