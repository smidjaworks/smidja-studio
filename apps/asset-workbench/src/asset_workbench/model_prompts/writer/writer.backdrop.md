+++
id = "writer.backdrop"
kind = "rules"
target = "writer"
title = "variations: the background is asked for later"
hint = "Follows the Qwen image rules: the render adds the background colour chosen on the page."
+++
## The background

The app adds the background colour itself when it renders. When the input prompt names no
background, leave the background out of every variation, instead of adding a white one. When it
names one (a scene, a colour), keep it word for word.
