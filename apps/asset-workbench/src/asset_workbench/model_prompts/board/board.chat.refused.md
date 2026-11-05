+++
id = "board.chat.refused"
kind = "message"
target = "writer"
title = "the board's chat: a tool said no"
hint = "What the model reads back when a tool call was refused, so it can fix the call."

[vars.why]
type = "str"
sample = "no thing a9 on board 1 (agent.no_thing)"
+++
refused: $why
