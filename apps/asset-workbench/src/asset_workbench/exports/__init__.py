"""What is written out of the workbench: each export gathers what it holds here, and
workbench-export writes it.

- ``bundle.py``: chosen images as a zip or into a folder, and the contact sheet.
- ``handoff.py``: the catalog's work items for an artist, as Markdown or CSV.
- ``board/``: a board as one zip, a module per format (``@board_format``).
- The catalog's own exports are its area's, in ``features/catalog/exports/``: ``game.py`` (the
  finished animations, packed into a game's folder), ``level.py`` (a level in no engine's words,
  written by its engine's adapter: Godot, Tiled, JSON) and ``engines.py`` (the engines they write
  for, a registry of export adapters).

A new export is a module here (or in its area's ``features/<area>/exports/`` when it reads
that area's services) that reads what it needs (the snapshot, the registry, the
gallery), makes each file's bytes (an engine's format is its adapter's, ``libs/export-<engine>``,
an ``export_model.Adapter``), and answers a
``workbench_export.FileSet``: the files and what it held back, and why. Writing into a game's
folder goes through ``workbench_export.GameFolder``, which plans each file first and keeps
what its owner changed there; never write into a user's folder by hand. Give it a route pair,
``.../plan`` (writes nothing) and the write, and their bodies and answers in
schemas/workbench-api. Its tests go in tests/export/, which affected-tests runs for this folder.

Nothing here is imported by ``__init__``, so the services can import a module of it without a cycle.
"""
