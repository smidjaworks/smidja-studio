+++
id = "chat.turn"
kind = "message"
target = "writer"
title = "chat edit: one earlier change and the prompt it gave"

[vars.at]
type = "int"
sample = 1

[vars.ask]
type = "str"
sample = "make it red"

[vars.prompt]
type = "str"
sample = "a red deer"
+++
CHANGE $at ASKED:
$ask
PROMPT AFTER CHANGE $at:
$prompt
