+++
id = "look.item"
kind = "fragment"
target = "image"
title = "a look's picture: one item and its slot"
hint = "$n is the item's picture's number (2 for the first item), $slot the slot it goes in."

[vars.n]
type = "int"
sample = 2

[vars.slot]
type = "str"
sample = "main hand"
+++
the item in picture $n in the $slot
