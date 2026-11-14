+++
id = "board.chat.limited"
kind = "message"
target = "writer"
title = "the board's chat: a call not run, past the limit"
hint = "What the model reads back for a call past the turn's limit."

[vars.max_calls]
type = "int"
sample = 12
+++
not run: this turn's $max_calls tool calls are spent. Call no more tools; answer the person now, in words: what you did, what you found, and what is left to do.
