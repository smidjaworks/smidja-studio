+++
id = "board.writer.with_board"
kind = "message"
target = "writer"
title = "start a board: the sentence with what the board holds"
hint = "Sent instead of the bare sentence when the writer reads the board."

[vars.sentence]
type = "str"
sample = "a cozy platformer about a fox"

[vars.context]
type = "str"
sample = "NOTE hero: a fox\npalette: #aabbcc"
+++
$sentence

The board already holds what follows. Build on it: stay consistent with it, add what it does not say, and never repeat a note it has. Where it has a palette, keep it and choose only colours that go with it and that it does not have yet.

$context
