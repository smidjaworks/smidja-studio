+++
id = "greet.tags"
kind = "fragment"
target = "image"
title = "the tags"

[vars.tags]
type = "list"
separator = ", "
sample = ["red", "small"]

[vars.mood]
type = "str"
sample = "calm"
required = false
+++
tags: $tags${mood}

