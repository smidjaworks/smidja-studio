+++
id = "view.instruction"
kind = "fragment"
target = "image"
title = "rotate: the instruction for one view"
hint = "$view is a side's words or ones written by hand; $camera, when the game has a view, is its camera with a comma before it."

[vars.view]
type = "str"
sample = "seen from behind"

[vars.keep]
type = "str"
sample = "colours and proportions"

[vars.camera]
type = "str"
required = false
sample = ", in a flat side view, the camera level with the character"
+++
the same character $view$camera, same pose, same outfit, $keep, plain white background
