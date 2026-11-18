"""a tag is a row: tags, its owners' join tables, rules, old spellings and pairs point at it

Revision ID: 0029
Revises: 0028
Create Date: 2026-11-18 12:00:00.000000

Until now a tag was a VARCHAR(24) copied into every store: the catalog's polymorphic ``tags``
(owner kind, owner id, tag), ``library_tags``, ``prompt_tags``, and the names ``tag_rules``,
``tag_aliases``, ``game_tags`` and ``tag_pairs`` pointed at. Now ``tags`` is the game's vocabulary,
``(id, name UNIQUE, made)``, and everything that carries or names a tag points at its row with a
real foreign key that cascades: ``library_tags``, ``prompt_tags``, ``character_tags``,
``background_tags`` and ``asset_tags`` (``ordinal``, and ``source``: ``hand``, ``rule`` or
``app``), ``tag_rules.tag_id``, ``tag_aliases.tag_id`` and ``tag_pairs (a_id, b_id)``.
``game_tags`` goes: a tag made by hand is ``made``.

Every name of every old store is cleaned the way ``marks.clean_tags`` reads what is stored
(spacing collapsed, lower case, cut to 24), an old spelling read as the tag kept for it, and
becomes one row. The join tables are rebuilt from
the old rows; a catalog tag whose item is gone (a background removed with its area, which the
old table could not cascade to) is left behind. A link's ``source`` is ``app`` for the words the
app writes (``edited variant variation rotate moves recolour look-*``), ``rule`` on an asset when
an auto-tag rule puts that tag and holds for it, and ``hand`` otherwise. A tag nothing points at
afterwards, and not made by hand, is not kept.

Only the tag tables are rebuilt, from rows read first: never ``library_entries`` or
``saved_prompts``, whose rebuild's DROP would cascade their tags away (see 0011, 0021).

The downgrade writes the name columns back from the rows. What it cannot say is lost: every
link's ``source``.
"""

import json
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0029"
down_revision: str | Sequence[str] | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The words the app writes: ``app`` links (``repository/tags.py`` keeps the same list).
APP_WORDS = frozenset({"edited", "variant", "variation", "rotate", "moves", "recolour"})
# Each catalog owner kind: its new join table, its owner column and the table it points at.
CATALOG = {
    "character": ("character_tags", "character_id", "characters"),
    "background": ("background_tags", "background_id", "backgrounds"),
    "asset": ("asset_tags", "asset_id", "assets"),
}
JOINS = (
    ("library_tags", "entry_id", "library_entries", 40),
    ("prompt_tags", "prompt_id", "saved_prompts", 8),
    *((table, owner, parent, 8) for table, owner, parent in CATALOG.values()),
)


def _clean(name: object) -> str:
    """A stored tag as ``marks.clean_tags(strict=False)`` reads it; blank when it is nothing."""
    text = " ".join(str(name or "").split()).lower()
    return text[:24].rstrip()


def _source(name: str) -> str:
    return "app" if name in APP_WORDS or name.startswith("look-") else "hand"


# ---- the new tables ---------------------------------------------------------------------------


def _source_column() -> sa.Column[str]:
    return sa.Column(
        "source", sa.VARCHAR(length=8), server_default=sa.text("'hand'"), nullable=False
    )


def _create_new() -> None:
    op.create_table(
        "tags",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=24), nullable=False),
        sa.Column("made", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tags")),
        sa.UniqueConstraint("name", name=op.f("uq_tags_name")),
    )
    for table, owner, parent, width in JOINS:
        op.create_table(
            table,
            sa.Column(owner, sa.VARCHAR(length=width), nullable=False),
            sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
            sa.Column("ordinal", sa.Integer(), nullable=False),
            _source_column(),
            sa.ForeignKeyConstraint(
                [owner],
                [f"{parent}.id"],
                name=op.f(f"fk_{table}_{owner}_{parent}"),
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["tag_id"], ["tags.id"], name=op.f(f"fk_{table}_tag_id_tags"), ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint(owner, "tag_id", name=op.f(f"pk_{table}")),
        )
        op.create_index(f"ix_{table}_tag_id", table, ["tag_id"], unique=False)
    op.create_table(
        "tag_rules",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("field", sa.VARCHAR(length=16), nullable=False),
        sa.Column("op", sa.VARCHAR(length=16), nullable=False),
        sa.Column("value", sa.VARCHAR(length=120), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_tag_rules_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tag_rules")),
    )
    op.create_index("ix_tag_rules_tag_id", "tag_rules", ["tag_id"], unique=False)
    op.create_table(
        "tag_aliases",
        sa.Column("alias", sa.VARCHAR(length=24), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_tag_aliases_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("alias", name=op.f("pk_tag_aliases")),
    )
    op.create_index("ix_tag_aliases_tag_id", "tag_aliases", ["tag_id"], unique=False)
    op.create_table(
        "tag_pairs",
        sa.Column("a_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("b_id", sa.VARCHAR(length=8), nullable=False),
        sa.CheckConstraint("a_id < b_id", name=op.f("ck_tag_pairs_ordered")),
        sa.ForeignKeyConstraint(
            ["a_id"], ["tags.id"], name=op.f("fk_tag_pairs_a_id_tags"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["b_id"], ["tags.id"], name=op.f("fk_tag_pairs_b_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("a_id", "b_id", name=op.f("pk_tag_pairs")),
    )
    op.create_index("ix_tag_pairs_b_id", "tag_pairs", ["b_id"], unique=False)


def _drop_new() -> None:
    op.drop_index("ix_tag_pairs_b_id", table_name="tag_pairs")
    op.drop_table("tag_pairs")
    op.drop_index("ix_tag_aliases_tag_id", table_name="tag_aliases")
    op.drop_table("tag_aliases")
    op.drop_index("ix_tag_rules_tag_id", table_name="tag_rules")
    op.drop_table("tag_rules")
    for table, *_ in JOINS:
        op.drop_index(f"ix_{table}_tag_id", table_name=table)
        op.drop_table(table)
    op.drop_table("tags")


# ---- the old tables ---------------------------------------------------------------------------


def _create_old() -> None:
    op.create_table(
        "tags",
        sa.Column("owner_kind", sa.VARCHAR(length=16), nullable=False),
        sa.Column("owner_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("owner_kind", "owner_id", "tag", name=op.f("pk_tags")),
    )
    op.create_table(
        "library_tags",
        sa.Column("entry_id", sa.VARCHAR(length=40), nullable=False),
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["entry_id"],
            ["library_entries.id"],
            name=op.f("fk_library_tags_entry_id_library_entries"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("entry_id", "tag", name=op.f("pk_library_tags")),
    )
    op.create_index("ix_library_tags_tag", "library_tags", ["tag"], unique=False)
    op.create_table(
        "prompt_tags",
        sa.Column("prompt_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.ForeignKeyConstraint(
            ["prompt_id"],
            ["saved_prompts.id"],
            name=op.f("fk_prompt_tags_prompt_id_saved_prompts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("prompt_id", "tag", name=op.f("pk_prompt_tags")),
    )
    op.create_index("ix_prompt_tags_tag", "prompt_tags", ["tag"], unique=False)
    op.create_table(
        "tag_rules",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("field", sa.VARCHAR(length=16), nullable=False),
        sa.Column("op", sa.VARCHAR(length=16), nullable=False),
        sa.Column("value", sa.VARCHAR(length=120), nullable=False),
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tag_rules")),
    )
    op.create_table(
        "tag_aliases",
        sa.Column("alias", sa.VARCHAR(length=24), nullable=False),
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("alias", name=op.f("pk_tag_aliases")),
    )
    op.create_table(
        "game_tags",
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("tag", name=op.f("pk_game_tags")),
    )
    op.create_table(
        "tag_pairs",
        sa.Column("a", sa.VARCHAR(length=24), nullable=False),
        sa.Column("b", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("a", "b", name=op.f("pk_tag_pairs")),
    )


def _drop_old() -> None:
    op.drop_index("ix_library_tags_tag", table_name="library_tags")
    op.drop_table("library_tags")
    op.drop_index("ix_prompt_tags_tag", table_name="prompt_tags")
    op.drop_table("prompt_tags")
    for table in ("tags", "tag_rules", "tag_aliases", "game_tags", "tag_pairs"):
        op.drop_table(table)


# ---- upgrade ----------------------------------------------------------------------------------


# A row read before the tables are rebuilt; its columns are read by name.
OldRow = sa.Row[tuple[object, ...]]
# An entry as the auto-tag rules read it, and a row to insert.
Fields = dict[str, object]


def _rows(query: str) -> list[OldRow]:
    return list(op.get_bind().execute(sa.text(query)).all())


class _Vocabulary:
    """The new ``tags`` rows, by cleaned name, made as they are first named. A stored name that
    is an old spelling (``tag_aliases``) is read as the tag kept for it, as a write would."""

    def __init__(self, aliases: dict[str, str]) -> None:
        self.aliases = aliases
        self.ids: dict[str, str] = {}
        self.made: set[str] = set()

    def name(self, stored: object) -> str:
        clean = _clean(stored)
        return self.aliases.get(clean, clean)

    def id(self, stored: object) -> str | None:
        from asset_workbench.catalog.db.base import new_id

        name = self.name(stored)
        if not name:
            return None
        if name not in self.ids:
            self.ids[name] = new_id()
        return self.ids[name]

    def write(self) -> None:
        if self.ids:
            op.get_bind().execute(
                sa.text("INSERT INTO tags (id, name, made) VALUES (:id, :name, :made)"),
                [
                    {"id": tag_id, "name": name, "made": name in self.made}
                    for name, tag_id in self.ids.items()
                ],
            )


def _rule_holds(
    vocab: _Vocabulary, entries: dict[str, Fields], rules: list[OldRow]
) -> dict[str, set[str]]:
    """``{entry id: the (clean) tags a rule puts on it}``, for the ``rule`` links."""
    from asset_workbench.catalog import tag_rules

    found: dict[str, set[str]] = defaultdict(set)
    checked = [
        {"field": r.field, "op": r.op, "value": r.value, "tag": vocab.name(r.tag)} for r in rules
    ]
    for entry_id, entry in entries.items():
        found[entry_id] = set(tag_rules.tags_for({**entry, "tags": []}, checked))
    return found


def _entries() -> dict[str, Fields]:
    """Every library entry as the rules read it."""
    found: dict[str, Fields] = {}
    for row in _rows("SELECT id, kind, prompt, label, project, extra FROM library_entries"):
        try:
            extra = json.loads(row.extra) if isinstance(row.extra, str) else (row.extra or {})
        except ValueError:
            extra = {}
        params = extra.get("params") if isinstance(extra, dict) else None
        found[row.id] = {
            "kind": row.kind,
            "prompt": row.prompt,
            "label": row.label,
            "project": row.project,
            "params": params if isinstance(params, dict) else {},
        }
    return found


def _links(
    vocab: _Vocabulary, owned: dict[str, list[str]], ruled: dict[str, set[str]] | None = None
) -> list[Fields]:
    """The join rows of ``{owner: [old names in order]}``: cleaned, once each, in order."""
    rows: list[Fields] = []
    for owner, names in owned.items():
        seen: list[str] = []
        for name in names:
            clean = vocab.name(name)
            if clean and clean not in seen:
                seen.append(clean)
        for ordinal, clean in enumerate(seen):
            source = _source(clean)
            if source == "hand" and ruled is not None and clean in ruled.get(owner, set()):
                source = "rule"
            rows.append(
                {"owner": owner, "tag": vocab.id(clean), "ordinal": ordinal, "source": source}
            )
    return rows


def _put(query: str, rows: list[Fields]) -> None:
    if rows:
        op.get_bind().execute(sa.text(query), rows)


def _prune() -> None:
    """A tag nothing points at, and not made by hand, is not kept."""
    users = [(table, "tag_id") for table, *_ in JOINS]
    users += [("tag_rules", "tag_id"), ("tag_aliases", "tag_id")]
    users += [("tag_pairs", "a_id"), ("tag_pairs", "b_id")]
    unused = " AND ".join(
        f"NOT EXISTS (SELECT 1 FROM {t} WHERE {t}.{c} = tags.id)" for t, c in users
    )
    op.get_bind().execute(sa.text(f"DELETE FROM tags WHERE made = 0 AND {unused}"))


@dataclass
class _Old:
    """Every old store, read before the tables are dropped."""

    catalog: list[OldRow]
    library: list[OldRow]
    prompts: list[OldRow]
    made: list[OldRow]
    rules: list[OldRow]
    aliases: list[OldRow]
    pairs: list[OldRow]
    owners: dict[str, set[object]]


def _read_old() -> _Old:
    return _Old(
        catalog=_rows("SELECT owner_kind, owner_id, tag FROM tags ORDER BY tag"),
        library=_rows("SELECT entry_id, tag FROM library_tags ORDER BY entry_id, ordinal"),
        prompts=_rows("SELECT prompt_id, tag FROM prompt_tags ORDER BY prompt_id, tag"),
        made=_rows("SELECT tag FROM game_tags"),
        rules=_rows("SELECT id, position, field, op, value, tag FROM tag_rules"),
        aliases=_rows("SELECT alias, tag FROM tag_aliases"),
        pairs=_rows("SELECT a, b FROM tag_pairs"),
        owners={
            kind: {r[0] for r in _rows(f"SELECT id FROM {parent}")}
            for kind, (_, _, parent) in CATALOG.items()
        },
    )


def _grouped(rows: Iterable[Sequence[object]]) -> dict[str, list[str]]:
    """``{owner: [names in order]}`` of ``(owner, name)`` rows."""
    found: dict[str, list[str]] = defaultdict(list)
    for owner, name in rows:
        found[str(owner)].append(str(name))
    return found


def _all_links(vocab: _Vocabulary, old: _Old) -> dict[str, list[Fields]]:
    """Every new join table's rows. A catalog tag whose item is gone is named, not linked."""
    by_item: dict[str, list[OldRow]] = defaultdict(list)
    for row in old.catalog:
        vocab.id(row.tag)
        if row.owner_kind in CATALOG and row.owner_id in old.owners[row.owner_kind]:
            by_item[row.owner_kind].append(row)
    ruled = _rule_holds(vocab, _entries(), old.rules) if old.rules else None
    return {
        "library_tags": _links(vocab, _grouped(old.library), ruled),
        "prompt_tags": _links(vocab, _grouped(old.prompts)),
        **{
            table: _links(vocab, _grouped(r[1:] for r in by_item[kind]))
            for kind, (table, _, _) in CATALOG.items()
        },
    }


def _old_spellings(old: _Old) -> dict[str, str]:
    """``{old spelling: the tag kept}``, cleaned; a tag is never its own old spelling."""
    found: dict[str, str] = {}
    for row in old.aliases:
        spelling, kept = _clean(row.alias), _clean(row.tag)
        if spelling and kept and spelling != kept:
            found[spelling] = kept
    return found


def _aliases(vocab: _Vocabulary) -> list[Fields]:
    """The old spellings, each pointing at its tag's row."""
    return [{"alias": a, "tag": vocab.id(t)} for a, t in vocab.aliases.items()]


def _pairs(vocab: _Vocabulary, old: _Old) -> list[Fields]:
    found: set[tuple[str, str]] = set()
    for row in old.pairs:
        a, b = vocab.id(row.a), vocab.id(row.b)
        if a and b and a != b:
            found.add((min(a, b), max(a, b)))
    return [{"a": a, "b": b} for a, b in sorted(found)]


def upgrade() -> None:
    """Upgrade schema."""
    old = _read_old()
    _drop_old()
    _create_new()
    vocab = _Vocabulary(_old_spellings(old))
    for row in old.made:
        if vocab.id(row.tag):
            vocab.made.add(vocab.name(row.tag))
    links = _all_links(vocab, old)
    rules = [
        {
            **{k: getattr(r, k) for k in ("id", "position", "field", "op", "value")},
            "tag": vocab.id(r.tag),
        }
        for r in old.rules
    ]
    pairs = _pairs(vocab, old)
    aliases = _aliases(vocab)

    vocab.write()
    for table, owner, *_ in JOINS:
        _put(
            f"INSERT INTO {table} ({owner}, tag_id, ordinal, source)"
            " VALUES (:owner, :tag, :ordinal, :source)",
            links[table],
        )
    _put(
        "INSERT INTO tag_rules (id, position, field, op, value, tag_id)"
        " VALUES (:id, :position, :field, :op, :value, :tag)",
        [r for r in rules if r["tag"]],
    )
    _put("INSERT INTO tag_aliases (alias, tag_id) VALUES (:alias, :tag)", aliases)
    _put("INSERT INTO tag_pairs (a_id, b_id) VALUES (:a, :b)", pairs)
    _prune()


# ---- downgrade --------------------------------------------------------------------------------


def downgrade() -> None:
    """Downgrade schema: the name columns back. Every link's ``source`` is lost."""
    names = {r.id: r.name for r in _rows("SELECT id, name FROM tags")}
    made = [r.name for r in _rows("SELECT name FROM tags WHERE made = 1")]
    library = _rows("SELECT entry_id, tag_id, ordinal FROM library_tags")
    prompts = _rows("SELECT prompt_id, tag_id FROM prompt_tags")
    catalog = [
        (kind, row.owner, row.tag_id)
        for kind, (table, owner, _) in CATALOG.items()
        for row in _rows(f"SELECT {owner} AS owner, tag_id FROM {table}")
    ]
    rules = _rows("SELECT id, position, field, op, value, tag_id FROM tag_rules")
    aliases = _rows("SELECT alias, tag_id FROM tag_aliases")
    pairs = _rows("SELECT a_id, b_id FROM tag_pairs")
    _drop_new()
    _create_old()
    _put(
        "INSERT INTO tags (owner_kind, owner_id, tag) VALUES (:kind, :owner, :tag)",
        [{"kind": k, "owner": o, "tag": names[t]} for k, o, t in catalog],
    )
    _put(
        "INSERT INTO library_tags (entry_id, tag, ordinal) VALUES (:owner, :tag, :ordinal)",
        [{"owner": r.entry_id, "tag": names[r.tag_id], "ordinal": r.ordinal} for r in library],
    )
    _put(
        "INSERT INTO prompt_tags (prompt_id, tag) VALUES (:owner, :tag)",
        [{"owner": r.prompt_id, "tag": names[r.tag_id]} for r in prompts],
    )
    _put(
        "INSERT INTO tag_rules (id, position, field, op, value, tag)"
        " VALUES (:id, :position, :field, :op, :value, :tag)",
        [
            {
                **{k: getattr(r, k) for k in ("id", "position", "field", "op", "value")},
                "tag": names[r.tag_id],
            }
            for r in rules
        ],
    )
    _put(
        "INSERT INTO tag_aliases (alias, tag) VALUES (:alias, :tag)",
        [{"alias": r.alias, "tag": names[r.tag_id]} for r in aliases],
    )
    _put("INSERT INTO game_tags (tag) VALUES (:tag)", [{"tag": name} for name in made])
    _put(
        "INSERT INTO tag_pairs (a, b) VALUES (:a, :b)",
        [
            {"a": min(names[r.a_id], names[r.b_id]), "b": max(names[r.a_id], names[r.b_id])}
            for r in pairs
        ],
    )
