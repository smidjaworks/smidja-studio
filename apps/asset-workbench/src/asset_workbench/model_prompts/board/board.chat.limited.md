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
not run: a turn makes at most $max_calls calls
