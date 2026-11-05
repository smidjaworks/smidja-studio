"""`GET /model-prompts`: every model prompt's text and variables. The page builds some of what a
model reads itself (a side's view, a move, an edit preset, the board's describe question), and
reads those words from here as it starts rather than holding them in its code."""

from __future__ import annotations

from fastapi import APIRouter

from ....model_prompts import PROMPTS

router = APIRouter()


@router.get("/model-prompts")
def model_prompts() -> dict:
    return {
        "prompts": [
            {
                "id": spec.id,
                "variant": spec.variant,
                "text": spec.body,
                "vars": [var.described() for var in spec.vars],
            }
            for spec in PROMPTS
        ]
    }
