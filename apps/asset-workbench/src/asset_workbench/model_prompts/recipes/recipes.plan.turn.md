+++
id = "recipes.plan.turn"
kind = "message"
target = "writer"
title = "the recipes planner: the person's line, what the run is made on, the plan so far"
hint = "Sent each turn: what the person asked, what the run reads, and the plan as it is."

[vars.text]
type = "str"
sample = "a walking sprite sheet of Ember, side view"

[vars.on]
type = "str"
sample = "the group \"Ember\" on board 1 (ideas)"

[vars.plan]
type = "str"
sample = "(none yet)"
+++
$text

The run is made on $on.

The plan as it is now:

$plan
