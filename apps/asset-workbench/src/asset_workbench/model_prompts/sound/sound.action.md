+++
id = "sound.action"
kind = "fragment"
target = "audio"
title = "sound: a character's action, as a sound prompt"
hint = "What generate… on a character's sounds starts from; the prompt is edited on the generate tab before it runs."

[vars.name]
type = "str"
sample = "fox"

[vars.description]
type = "str"
sample = "a small red fox girl who carries a paper lantern"

[vars.action]
type = "str"
sample = "jump"
+++
a short game sound effect of $name ($description) as it does this: $action. One clean take, close and dry, no music, no voice unless the action is a spoken line.
