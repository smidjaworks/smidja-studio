+++
id = "greet.hello"
kind = "system"
target = "writer"
title = "say hello"
hint = "what the model is told first"

[vars.name]
type = "str"
sample = "Ana"

[vars.count]
type = "int"
sample = 3
+++
Hello $name, here are $count notes. Answer as {"notes": []}; it costs $$0.
