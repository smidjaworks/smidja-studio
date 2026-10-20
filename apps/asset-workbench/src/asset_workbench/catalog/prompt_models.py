"""What the prompt library's routes accept."""

from __future__ import annotations

from pydantic import BaseModel


class SaveBody(BaseModel):
    # Each {prompt, label, tags, parent_id}; tags and the saved prompt this is a variation of are optional.
    prompts: list[dict]


class StyleBody(BaseModel):
    name: str
    line: str


class SearchBody(BaseModel):
    name: str
    query: str


class ParentBody(BaseModel):
    id: str
    parent_id: str | None = None


class EditBody(BaseModel):
    id: str
    prompt: str
    label: str | None = None


class RestoreBody(BaseModel):
    id: str
    version_id: str


class TagBody(BaseModel):
    id: str
    add_tags: list[str] | None = None
    remove_tags: list[str] | None = None
