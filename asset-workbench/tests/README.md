# Tests

Two suites, kept apart on purpose.

| | where | what it drives | needs a browser | speed |
|---|---|---|---|---|
| regular | `tests/` | the library and the server over HTTP, with a fake LLM and a fake ComfyUI | no | seconds |
| e2e | `tests/e2e/` | the real page in Chrome or Edge, the way a person uses it | yes | tens of seconds |

```powershell
uv run pytest                      # both
uv run pytest --ignore=tests/e2e   # regular only (or: -m "not e2e")
uv run pytest tests/e2e            # e2e only (or: -m e2e)
```

Anything under `tests/e2e/` is marked `e2e` automatically (see `pytest_collection_modifyitems`
in `conftest.py`), so the marker and the folder cannot drift apart.

## Which one a new test belongs in

- Checks a rule, a route's answer, a file written, a state machine: **regular**. Start the app
  with the `workbench` fixture and call it with `get_json` / `post_json`. If a bug only shows once
  the page is involved (a click, a layout, what is on screen), it is an e2e test.
- Needs a click, a rendered element, a console error or a theme: **e2e**. These are slower and
  can be timing sensitive, so keep each to one behaviour, wait on what the page shows
  (`expect(...)`) and never on a `sleep`, and finish with `assert page.problems == []`.

## e2e files

- `test_page_smoke.py`: one behaviour per test (select renders, build a set, the pipeline dialog,
  the generate page's latest run, retry, jobs that overlap).
- `test_shell.py`: what is around the steps: the landing page and project tabs, the library with
  nothing open, the settings dialog (saving, the connection test, the API key) and the theme.
- `test_writer.py`: the writer model through the page: rewriting one prompt, refilling culled
  ones, and a writer that cannot be reached (in the prompts step and in a refine round).
- `test_controls.py`: the shared dropdown where it is hard on it: a long list (it stays in the
  window, scrolls and can be searched), a list inside a dialog that scrolls, and closing it.
- `test_journey.py`: whole paths. The build half, from a folder of images to a packed sheet in
  both themes, and the make half, from the landing page to renders kept and a frame set on pick.

All use the shared fixtures in `tests/conftest.py`: `workbench` (the running app with fakes),
`bare_workbench` (the same with no project open, so the page starts on the landing page; check
`problems_beyond_no_project(page)` there, since the page learns it has no project from a 409),
`page` (Playwright's page plus `page.problems`: console errors, uncaught exceptions and failed
requests). The browser is the Chrome or Edge already installed (`CHROME` picks one); the e2e
tests skip when there is none.
