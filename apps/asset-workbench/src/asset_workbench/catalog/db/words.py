"""``library_words``: SQLite's word index (FTS5) over the assets' names, tags and prompts.

Not an entity: a virtual table, found by ``rowid``, which is the entry's ``position`` (a whole
number each has alone; ``library_entries``' own ``rowid`` may change when the file is compacted).
Triggers keep it, so whatever writes an entry, a tag or a tag's name, the index follows in the same
transaction. SQLite drops a table's triggers with the table: a migration that rebuilds
``library_entries``, ``library_tags`` or ``tags`` (a batch) runs ``CREATE`` again after ``DROP``.

It splits text into every three letters in a row (``trigram``), so a word is found inside another
as a scan would find it (``walk`` in ``walking``); a word shorter than ``SHORTEST`` is not in it.
"""

from __future__ import annotations

TABLE = "library_words"
SHORTEST = 3

_TRIGGERS = (
    "library_words_entry_added",
    "library_words_entry_changed",
    "library_words_entry_gone",
    "library_words_tag_added",
    "library_words_tag_gone",
    "library_words_tag_changed",
    "library_words_tag_renamed",
)


def _tags_of(entry: str) -> str:
    """The names of the tags of ``entry`` (SQL), one a line so no word spans two."""
    return (
        "coalesce((SELECT group_concat(tags.name, char(10)) FROM library_tags"
        f" JOIN tags ON tags.id = library_tags.tag_id WHERE library_tags.entry_id = {entry}), '')"
    )


def _added(entry: str) -> str:
    return (
        f"INSERT INTO {TABLE} (rowid, label, tags, prompt) VALUES ({entry}.position,"
        f" coalesce({entry}.label, ''), {_tags_of(f'{entry}.id')}, coalesce({entry}.prompt, ''));"
    )


def _retagged(entry: str) -> str:
    """The tags of ``entry`` (SQL) written again; nothing for one that is gone."""
    return (
        f"UPDATE {TABLE} SET tags = {_tags_of(entry)}"
        f" WHERE rowid = (SELECT position FROM library_entries WHERE id = {entry});"
    )


CREATE: tuple[str, ...] = (
    f"CREATE VIRTUAL TABLE {TABLE} USING fts5(label, tags, prompt, tokenize = 'trigram')",
    f"INSERT INTO {TABLE} (rowid, label, tags, prompt) SELECT position, coalesce(label, ''),"
    f" {_tags_of('library_entries.id')}, coalesce(prompt, '') FROM library_entries",
    f"CREATE TRIGGER library_words_entry_added AFTER INSERT ON library_entries"
    f" BEGIN {_added('new')} END",
    "CREATE TRIGGER library_words_entry_changed"
    " AFTER UPDATE OF id, position, label, prompt ON library_entries"
    " WHEN old.id IS NOT new.id OR old.position IS NOT new.position"
    " OR old.label IS NOT new.label OR old.prompt IS NOT new.prompt"
    f" BEGIN DELETE FROM {TABLE} WHERE rowid = old.position; {_added('new')} END",
    "CREATE TRIGGER library_words_entry_gone AFTER DELETE ON library_entries"
    f" BEGIN DELETE FROM {TABLE} WHERE rowid = old.position; END",
    "CREATE TRIGGER library_words_tag_added AFTER INSERT ON library_tags"
    f" BEGIN {_retagged('new.entry_id')} END",
    "CREATE TRIGGER library_words_tag_gone AFTER DELETE ON library_tags"
    f" BEGIN {_retagged('old.entry_id')} END",
    "CREATE TRIGGER library_words_tag_changed AFTER UPDATE OF entry_id, tag_id ON library_tags"
    f" BEGIN {_retagged('old.entry_id')} {_retagged('new.entry_id')} END",
    "CREATE TRIGGER library_words_tag_renamed AFTER UPDATE OF name ON tags"
    " WHEN old.name IS NOT new.name"
    f" BEGIN UPDATE {TABLE} SET tags = (SELECT {_tags_of('entry.id')} FROM library_entries entry"
    f" WHERE entry.position = {TABLE}.rowid) WHERE rowid IN (SELECT entry.position"
    " FROM library_tags JOIN library_entries entry ON entry.id = library_tags.entry_id"
    " WHERE library_tags.tag_id = new.id); END",
)
DROP: tuple[str, ...] = (
    *(f"DROP TRIGGER IF EXISTS {name}" for name in _TRIGGERS),
    f"DROP TABLE IF EXISTS {TABLE}",
)


def is_index_table(name: str | None) -> bool:
    """Whether ``name`` is the index or one of the tables SQLite keeps it in, which no entity
    describes: a comparison of the entities with the file passes over them."""
    return name is not None and (name == TABLE or name.startswith(f"{TABLE}_"))
