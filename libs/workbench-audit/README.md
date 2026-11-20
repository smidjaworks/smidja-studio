# workbench-audit

The audit trail's marks. What is logged is marked where it is written, with
`@audited`. The context a call runs in (the request, the project, the job) is
carried along. The host installs the sink the entries land in. Until it does,
the marks record nothing.

asset-workbench keeps the trail in `audit.sqlite3` and shows it in its log
dock. asset-workbench marks its own code (sprite-workbench's stages included, where it mounts them). The
command-line tools are never marked: the host marks the clients it builds from
them, with `audited_calls`. It is a library only: no command, no pages, and no
dependencies outside the standard library.

## What it holds

| Module          | What it gives                                                                        |
| --------------- | ------------------------------------------------------------------------------------ |
| `model.py`      | `AuditEntry`: source, action, level, target, status, duration, context, detail       |
| `context.py`    | `scope(project=, request_id=, job_id=)` and `current()`, on a `ContextVar`; `safely` |
| `aspect.py`     | `@audited`, `@audited_class`, `audited_calls(obj, source, methods)`                  |
| `middleware.py` | `AuditMiddleware`: one entry per POST, PUT, PATCH or DELETE (plain ASGI)             |
| `logs.py`       | `AuditHandler`: `logging` warnings and errors as `server` entries                    |
| `sink.py`       | `AuditSink` (`record(entry)`), `install`, `uninstall`, `record`                      |

## Marking

```python
from workbench_audit import audited


class RenderJobs:
    @audited(
        "job",
        target=lambda self, entry_id, kind, *_: kind,
        scope=lambda self, entry_id, *_: {"job_id": entry_id},
        announce=True,
    )
    def run(self, entry_id, kind, body, keep): ...
```

The options are:

- `target`: what the call ran on.
- `outcome(result)`: a short status, such as `"8 images"`.
- `scope`: context set while the call runs. Use it for work on a thread of its own, which
  starts with an empty context.
- `announce`: also record the start of the call.
- `stops`: exceptions that mean the work stopped as asked. They are recorded as info, not as errors.
- `streams`: the call returns an iterator. Its entry is recorded when the iterator is used up.
- `after()`: detail fields known only once the call or its stream has ended, such as the token
  counts a client reads off the reply.

An exception is recorded as an error and raised on unchanged. A describing lambda that fails
leaves its field empty and never fails the call.

A tool's object is marked where the host hands it out:

```python
client = audited_calls(ComfyClient(host), "comfy", {"queue": None, "interrupt": None})
```

## Sources and levels

The sources are `request`, `comfy`, `llm`, `job` and `server`. The levels are `info`, `warn`
and `error`. Reads (GET) are not recorded.
