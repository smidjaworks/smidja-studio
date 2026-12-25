# workbench-fs

The file system behind one interface. What differs between Windows and Linux about files (how two
paths compare, what a typed path means, how a file is replaced while someone reads it) is asked of
one `FileSystem`, and each system answers in its own adapter. It is a library only: no command, no
pages, and no dependencies outside the standard library. It knows nothing of the app.

asset-workbench, sprite-workbench, workbench-core, workbench-export and workbench-sync are its
users ([ADR 0011](../../docs/adr/0011-files-behind-workbench-fs.md)). The command-line tools are
not: they stand alone.

## What it holds

| Module       | What it gives                                                                                      |
| ------------ | -------------------------------------------------------------------------------------------------- |
| `system.py`  | `FileSystem`: the interface, and everything that is the same on every system                       |
| `windows.py` | `Windows`: any case, `%NAME%`, files read sharing delete and replaced by a POSIX rename, with retry |
| `posix.py`   | `Posix`: Linux and macOS; names as they are, `$NAME`, a plain rename                               |
| `calls.py`   | `current()`, `for_name()`, and the current system's file calls as plain functions                  |
| `jsonfile.py` | `JsonFile` and `read_json`: a JSON document read, changed and written back without losing it      |
| `names.py`   | what a name must be to be a file on every system: `name_problem`, `same_name`, `portable_name`, `portable_part` |

`current()` is the one this runs on, `for_name("win32")` any other. Both adapters load on every
system, so a test asks the Windows one its pure questions on Linux too.

## Using it

```python
from workbench_fs import current, write_atomic

files = current()
files.typed('"~/games/fox"')  # a path as a person typed it: quotes, ~, file://, %NAME% or $NAME
files.same(one, other)  # one file or folder? links followed, any case on Windows
files.key(path)  # one spelling per place, for a dict or a set
files.relative(path, folder)  # from the folder, or None when outside; the disk is not asked

write_atomic(path, text)  # whole or not at all, even while the file is being read
```

| Asked                                      | Same everywhere | Windows                        | Linux, macOS             |
| ------------------------------------------ | --------------- | ------------------------------ | ------------------------ |
| `key`, `same`, `relative`                  | yes, on `fold`  |                                |                          |
| `fold`                                     |                 | lower case, `\`                | as it is                 |
| `folds_case`                               |                 | `True`                         | `False`                  |
| `typed`                                    | yes, on the three below |                        |                          |
| `home`, `expand`, `from_url`               |                 | `USERPROFILE`, `%NAME%`, `C:/` and `//server/` | `HOME`, `$NAME`, `/` |
| `write_bytes`, `write_text`, `copy`        | yes, on `replace` |                              |                          |
| `move_folder`                              |                 | a rename, asked again while a file in it is read | a rename |
| `replace`, `read_bytes`                    |                 | POSIX rename, shared read, retry | `os.replace`, a plain read |

`write_atomic`, `write_atomic_bytes`, `copy_atomic` and `read_text_shared` are the current system's
as plain functions.

A JSON document that is read, changed and written back goes through `JsonFile`: a missing file reads
as empty, a broken one is set aside as `<name>.corrupt-<time>` first, and one that cannot be read
now raises, since an empty answer would be written over it. `update(change)` holds the file's lock
for all three steps, `lock` is that lock, one for every `JsonFile` of a path in the process.
`read_json` is for a reader that only looks: empty whatever the reason, and nothing set aside.

What is not here: reading, listing, copying and deleting, which `pathlib` and `shutil` do alike on
every system; and programs, the file manager and how the app is installed, which are
asset-workbench's own (`asset_workbench/platforms/`).

## A new question

Something about files that differs between systems is a method here: shared in `FileSystem` when it
can be said through the ones there are, else abstract there and answered in both adapters.

## Tests

`uv run pytest` (through `python scripts/docker_tests.py libs/workbench-fs` on this machine). A
question answered without the disk is asked of both adapters everywhere; reading and replacing are
tested on the system the tests run on. In Docker that is Linux, so on Windows
`scripts/affected-tests.py --run` runs `tests/test_system.py` on the host as well.
