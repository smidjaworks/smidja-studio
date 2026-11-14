+++
id = "board.chat.calls_left"
kind = "message"
target = "writer"
title = "the board's chat: how many calls are left"
hint = "Added to a call's answer when the turn has few calls left, so the model writes what matters before they run out."

[vars.left]
type = "int"
sample = 2
+++
($left tool calls left in this turn: put what you found onto the board now, then answer in words)
