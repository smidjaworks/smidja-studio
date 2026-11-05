+++
id = "rotate.still"
kind = "message"
target = "writer"
title = "rotate: the picture a clip's motion is drafted from"
hint = "$camera, when the game has a view, is its camera with a comma before it."

[vars.name]
type = "str"
sample = "fox girl"

[vars.view]
type = "str"
sample = "seen from behind"

[vars.camera]
type = "str"
required = false
sample = ", in a flat side view, the camera level with the character"
+++
$name, $view$camera
