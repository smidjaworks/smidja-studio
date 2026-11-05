"""`GET /health`: whether this server answers. The page asks every few seconds and warns
while it does not; nothing is looked up, so a busy server still answers at once."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"ok": True}
