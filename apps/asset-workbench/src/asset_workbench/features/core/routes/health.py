"""`GET /health`: whether this server answers. The page asks every few seconds and warns
while it does not. Nothing is looked up, and it is answered on the server's loop, so it waits
neither for a lock nor for a free thread of the pool a busy server has filled."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, bool]:
    return {"ok": True}
