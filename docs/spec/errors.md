# Errors

How asset-workbench (and the sprite-workbench stages it mounts) says no. The
server never translates; it answers what the page needs to translate.

## The shape

Every failure answer, whatever its status, is one object (`Error` in
`schemas/workbench-api`):

```json
{
  "code": "board.limit_reached",
  "message": "a game holds at most 8 boards; remove one first",
  "params": {"max": 8},
  "errors": []
}
```

| key       | what it is                                                                     |
| --------- | ------------------------------------------------------------------------------ |
| `code`    | what went wrong, as a stable word: the page keys a translation on it           |
| `message` | the sentence in English, worded for the person (see `docs/design/foundations/voice.md`); the page shows it until it translates, and tests assert on it |
| `params`  | the values the sentence is built from, by name; `{}` when it has none          |
| `errors`  | the problems behind this one, each `{code, message, field?, params}`; `[]` otherwise |

A refused body lists every bad field in `errors`, each with its `field`
(dotted: `items.3.name`); the error itself is the first of them. The status
keeps saying what kind of failure it is (400, 404, 409, 502, 500, see
`service.yaml`); `code` is the finer word. An answer's own `error` field (the
ComfyUI health, the LLM test, a prompt run that stopped
part-way) holds the same object. A render's per-image `error` is still
ComfyUI's text as a string.

## Codes

- Lowercase, dotted, `area.what`: `board.limit_reached`, `llm.no_key`,
  `validation.missing`.
- A code never changes meaning and is never reused. A changed sentence keeps
  its code if it still means the same; a new meaning is a new code.
  A code no longer raised stays registered (in `CODES`, `ErrorCode` and the Czech), marked
  `retired:` with the code that says it now, so an answer kept from before still reads.
  The one exception is `level.*`: the levels left for an app of their own
  ([ADR 0016](../adr/0016-levels-in-an-app-of-their-own.md)) and nothing keeps their answers, so
  those codes are gone, and are not to be used again.
- When nothing more specific was said, a handler's fallback answers. A bare
  builtin (`KeyError`, `ValueError`, `TypeError`, `IndexError`) is not among
  them in the app: one that reaches a handler is a bug, `internal`, logged with
  its traceback (see [the boundary](#the-boundary)). sprite-workbench's own
  handlers (one table, `ANSWERS`) answer the same: 500 `internal`; a stage refuses a knob
  with an `Invalid`, a frame with a `NoFrame`.

| code                 | status | from                                               |
| -------------------- | ------ | -------------------------------------------------- |
| `bad_request`        | 400    | an `HTTPException`                                 |
| `validation.missing`, `validation.invalid`, `validation.json`, `validation.not_object` | 400 | a body pydantic refused |
| `forbidden`          | 403    | workbench-core's loopback guard                    |
| `not_found`          | 404    | `FileNotFoundError`, a route's own 404             |
| `no_route`           | 404    | a path or method nothing answers                   |
| `no_frame`           | 404    | `NoFrame` (a position outside the frames), a frame whose file has gone |
| `conflict`           | 409    | an `HTTPException(409)`                            |
| `conflict.exists`    | 409    | `FileExistsError`, a refused overwrite             |
| `conflict.stale`, `conflict.no_sheet` | 409 | the build stages' `StaleStage`, `NoSheet` |
| `busy`               | 409    | a render already running                           |
| `catalog.unreadable` | 409    | `CatalogUnreadable`                                |
| `game.unnamed`       | 409    | `request_studio`: a game route asked for without `/games/<id>/` |
| `upstream.comfy`, `upstream.llm` | 502 | `ComfyError`, `LlmError`                  |
| `comfy.key_refused`, `comfy.key_needed` | 502 | comfy-batch's `Refused`: a hosted ComfyUI would not take the key, or asks for one and none is stored |
| `disk`               | 500    | `OSError`, a file missing from the install         |
| `internal`           | 500    | anything else, a bare builtin too (`params.type` is the exception's class) |

## Saying no with a code

Raise one of the refusals, in a route or a service of either project: the app
imports them from `sprite_workbench.web.errors`, a stage from `sprite_workbench.refusals`
(the same classes, with no web, so `edit.py` or `pack.py` can raise them without
importing FastAPI). Each is also the builtin it replaces, so a caller's
`except ValueError` and a test's `pytest.raises(KeyError)` still hold, and the
status stays what that builtin always answered:

| kind       | is also            | status |
| ---------- | ------------------ | ------ |
| `Invalid`  | `ValueError`       | 400    |
| `Missing`  | `KeyError`         | 404    |
| `Gone`     | `FileNotFoundError` | 404   |
| `Exists`   | `FileExistsError`  | 409    |
| `NoFrame`  | `IndexError`       | 404, `no_frame` (`positions.at`) |
| `Conflict` | (only a `Refusal`) | 409    |
| `Refusal`  | (the base)         | 400, or `status=` |

```python
raise Invalid(
    "board.limit_reached", "a game holds at most {max} boards; remove one first", max=MAX_BOARDS
)
```

The message is formatted from the params, so the English and the values the
page translates from cannot drift apart. `params` holds every value the
sentence uses, by name, and nothing else; a path or an enum is sent as its words.
`error_body(code, message, params)` builds the object for an answer's `error`
field; `error_of(exc, code)` builds it from an exception (a `Refusal`'s own, or
`code` with the exception's words).

Every code is registered, with the names of its params: the fallbacks and the
stages' in `sprite_workbench.refusals.CODES`, the app's in
`asset_workbench.web.errors.CODES` (which takes the stages'). The schema's
`ErrorCode` enum names the same codes. `tests/core/test_error_codes.py` reads
every refusal in both projects' source and fails when a code is not a literal,
is not registered, is given other params than registered, or its message's
`{placeholders}` differ from its params, and when the schema's enum differs
from `CODES`. A new code is a line in `CODES` and one in `ErrorCode`.

## The boundary

The tools and the libraries that know nothing of the app stay as they are: they
raise builtins (`ValueError` for a bad knob, `KeyError` for no such name) or
their own exceptions. The server is where those become refusals: the call site
that hands a lib or tool what the page asked catches what it can raise and
raises a `Refusal` with a code. `workbench-flags` raises `UnknownFeature`,
`LockedFeature` and `NotAFlag`, each naming its feature, and
`services/feature_service.py` says them as `features.unknown`, `features.locked`
and `features.not_bool` (params `feature`). `workbench-files` raises `Refused`
with a `Reason` (not accepted, not allowed, too large, unreadable, mismatch,
probe failed), the file's name, its kind and the limit; `uploads.read` hands it
to the route's own function, which answers the code that place has always said
(import's `assets.import_*`, `library.not_sound`, `source.too_large`, ...).

What the server raises itself is a `Refusal` from the start, never a bare
builtin: `tests/core/test_no_bare_builtin_raises.py` reads `src/asset_workbench/`
and fails on a `raise KeyError(...)` (or `ValueError`, `TypeError`, `IndexError`,
`LookupError`) outside a pydantic validator (pydantic answers those as
`validation.*`) and the few it lists, each a bug and not a refusal, with why.

So a builtin that reaches the app's handlers was missed at a call site: it
answers 500 `internal` and is logged at ERROR with its traceback (the trail
keeps error lines). A refusal is logged at INFO, which the trail leaves out.

## The page

`lib/api.ts` (and the build pages' `stages/build/api.ts`) throw a `ServerError` on a no:
`message`, `status`, `code`, `params`, `errors`. Every request names the game the window shows in
its address (`addressOf`, [shell](sections/shell.md), State). Everything that shows an
error shows `errorText(e)` (`lib/i18n.ts`): the page's language's sentence for
the code, filled from the params, or `e.message` when it has none
([i18n](i18n.md)). Code that decides on an error reads `e.code`.

## Code map

- `libs/sprite-workbench/src/sprite_workbench/refusals.py`: the shape
  (`error_body`, `sub_error`), `Refusal` and its kinds, `CODES` (fallbacks and
  stages).
- `libs/sprite-workbench/src/sprite_workbench/web/errors.py`: re-exports those,
  with `answer`, `error_of` and the base handlers (`ANSWERS`: which exceptions that are not
  refusals answer what).
- `apps/asset-workbench/src/asset_workbench/web/errors.py`: the app's `CODES`
  and its own handlers, installed after the stages'.
- `libs/workbench-core/src/workbench_core/middleware.py`: the 403.
- `libs/workbench-audit/src/workbench_audit/middleware.py`: records a refused
  request's `message` and `code`.
- `schemas/workbench-api/schema/components/schemas/common.yaml`: `Error`, `SubError`.
- Tests: `apps/asset-workbench/tests/core/test_error_messages.py` (the shape),
  `test_error_codes.py` (the registry), `test_no_bare_builtin_raises.py` (the boundary);
  `schemas/workbench-api/tests/test_schema.py::test_every_failure_answer_is_the_one_error_shape`.
