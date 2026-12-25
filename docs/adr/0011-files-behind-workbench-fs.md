# ADR 0011: what systems differ in about files is one library, workbench-fs

- **Status:** accepted (2026-12-23)
- **Deciders:** ppincak
- **Touches:** `libs/workbench-fs` (new), `libs/workbench-core`, `libs/workbench-sync`,
  `libs/workbench-export`, `libs/sprite-workbench`, `apps/asset-workbench` (`platforms/`,
  `sources.py`, `stored_paths.py`, `game_ids.py`, the routes and services that read a typed path)
- **Related:** [ADR 0010](0010-os-specific-code-behind-platforms.md) (the seams this one takes
  files out of), [workbench-fs](../../libs/workbench-fs/README.md)

## Context

ADR 0010 put the server's system calls behind `asset_workbench.platforms`. That covered programs,
not files, and files were spread wider than the app:

- Writing a file whole was written six times. Each copy retried where Windows refuses a rename, but
  only workbench-core's also read and renamed in the way that is not refused at all. A document
  kept by workbench-sync, an export or a saved sheet could still fail while something read it.
- Whether two paths are one place was `os.path.normcase` in five modules.
- A typed path was `Path(text.strip()).expanduser()` in each route, or a little less.
- What a name must be to be a file on every system lived in sprite-workbench, and the app took it
  from there.

The libraries cannot ask `platforms`, which is the app's.

## Decision

1. **One library, `libs/workbench-fs`, standard library only.** `FileSystem` is the interface: what
   is the same everywhere is written once in it, and what is not is left to an adapter, `Windows`
   or `Posix` (Linux and macOS). `current()` is the one this runs on.
2. **It holds what systems differ in about files:** comparing paths (`fold`, `key`, `same`,
   `relative`, and `folds_case`, which the page asks through `/system.json`), reading a typed one (`typed`), writing and reading a file while others do
   (`write_bytes`, `copy`, `read_text`), and the names every system takes. `pathlib` already reads,
   lists and deletes alike everywhere, so that is not wrapped.
   Since 2026-12-25 it also holds the JSON store (`JsonFile`, `read_json`), which was
   workbench-core's: only the app takes that one, so the libraries read their documents by hand and
   took a refused read for an empty file, then wrote it back. workbench-core still exports it.
3. **A library may take it.** workbench-core, workbench-sync, workbench-export and sprite-workbench
   do, and their own writers are gone. The command-line tools do not: they stand alone, and
   sprite-packer and palette-extractor keep their copies.
4. **Programs stay in the app.** `platforms.current()` is now three small interfaces, `programs`,
   `processes` (the file manager among them) and `install`, each with its adapter in `windows.py`,
   `linux.py`, `mac.py` or, where those two agree, `posix.py`.
5. **A test holds it:** outside its migrations, the app calls neither `os.path.normcase`,
   `os.path.expandvars` nor `expanduser` (`tests/core/test_platforms.py`).

## What it costs

- workbench-sync and workbench-export had no dependency at all; they have one now, itself without
  any. A consumer outside asset-workbench lists workbench-fs's path beside theirs, since uv reads
  path sources from the root project only.
- A typed path is read more generously than before, on Windows too: quotes, `%NAME%` and `file://`
  are understood wherever `~` was.
- The desktop window is Go and cannot use it; it keeps its own pair of files (`internal/desktop`).
