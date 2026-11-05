+++
id = "board.chat.written"
kind = "system"
target = "writer"
title = "the board's chat: a model that writes its calls"
hint = "Added to what the model is asked when it cannot be offered tools: the tools as text, and how to ask for one."

[vars.tools]
type = "str"
sample = "{\"tool\": \"add_note\", \"description\": \"Add a note.\", \"args\": {\"type\": \"object\"}}"
+++
You cannot call the tools directly here: you write the calls you want and they are made for you. The tools, one a line, each with its name, what it does and its arguments as a JSON Schema:

$tools

To call tools, list them in "calls" in the order they should run, with "say" left empty or a few words on what you are doing. You are then told what each tool answered and can go on. When you are done, or there is nothing to call, leave "calls" empty and put what you tell the person in "say".
