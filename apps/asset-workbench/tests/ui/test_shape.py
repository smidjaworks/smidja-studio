"""No function in a typed page module runs long (docs/spec/preact-conventions.md, Shape).

A component or hook is meant to stay near 50 lines and a plain function near 30; this check
holds the line at 80, so a module that grows a function past it splits it into named parts
instead. Only the `.ts` and `.tsx` modules are held to it: a `.js` one meets it when it is
converted. `BASELINE` names what was over it when the check came in, each with its reason;
the list only shrinks.

A function is a `function name(` or a `const name = (…) =>` / `= function` at the start of a
line, and it runs to the last line indented deeper than its first, plus the closing brackets
back at its own indent. The page is formatted, so indentation says where a body ends without
parsing TypeScript (a quote in JSX text would trip a tokenizer that skips strings)."""

from __future__ import annotations

import re
from pathlib import Path

from asset_workbench.ui.pagebuild import STATIC, SUFFIXES, page_modules

LIMIT = 80

# "path:Name" -> why it is still over LIMIT. Remove a row when its function is split.
BASELINE: dict[str, str] = {
    "ui/reorder.tsx:useReorder": "converted before the limit; one drag's start, move and drop, "
    "to split when ui/ converts",
}

DECLARED = re.compile(
    r"^(?P<indent>[ \t]*)(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*"
    r"(?P<name>[A-Za-z_$][\w$]*)"
)
ASSIGNED = re.compile(
    r"^(?P<indent>[ \t]*)(?:export\s+)?(?:const|let)\s+(?P<name>[A-Za-z_$][\w$]*)\s*"
    r"(?::[^=]*)?=\s*(?:async\s+)?(?P<rest>.*)$"
)
CLOSERS = ("}", ")", "]")
ARROW_LOOKAHEAD = 6


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def _extent(lines: list[str], start: int) -> int:
    """The index of the last line of the function starting at `start`."""
    own = _indent(lines[start])
    end = start
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if not line.strip():
            continue
        depth = _indent(line)
        if depth > own or (depth == own and line.lstrip().startswith(CLOSERS)):
            end = index
            continue
        break
    return end


def _is_function(lines: list[str], start: int, end: int, rest: str) -> bool:
    """Whether an assignment's right side is a function: `function`, `x =>`, or a
    parenthesised (or generic) parameter list followed by an arrow within its first lines."""
    if rest.startswith("function") or re.match(r"[A-Za-z_$][\w$]*\s*=>", rest):
        return True
    if not rest.startswith(("(", "<")):
        return False
    head = "\n".join(lines[start : min(end + 1, start + ARROW_LOOKAHEAD)])
    return "=>" in head


def functions(path: Path) -> list[tuple[str, int]]:
    """Each named function in the module, with how many lines it runs."""
    lines = path.read_text(encoding="utf-8").splitlines()
    found = []
    for index, line in enumerate(lines):
        declared = DECLARED.match(line)
        assigned = None if declared else ASSIGNED.match(line)
        if not (declared or assigned):
            continue
        end = _extent(lines, index)
        if declared:
            name = declared["name"]
        elif _is_function(lines, index, end, assigned["rest"]):
            name = assigned["name"]
        else:
            continue
        found.append((name, end - index + 1))
    return found


def typed_modules() -> list[Path]:
    return [path for path in page_modules() if path.suffix in SUFFIXES]


def too_long() -> dict[str, int]:
    return {
        f"{path.relative_to(STATIC).as_posix()}:{name}": length
        for path in typed_modules()
        for name, length in functions(path)
        if length > LIMIT
    }


def test_no_typed_function_runs_over_the_limit():
    over = {key: length for key, length in too_long().items() if key not in BASELINE}
    assert over == {}, f"split these into named parts (limit {LIMIT} lines): {over}"


def test_the_baseline_names_only_what_is_still_over():
    still = too_long()
    gone = [key for key in BASELINE if key not in still]
    assert gone == [], f"now within {LIMIT} lines; take them out of BASELINE: {gone}"


def test_the_measure_sees_both_kinds_of_function(tmp_path):
    module = tmp_path / "sample.tsx"
    module.write_text(
        "export function Long(): JSX.Element {\n"
        + "  const x = 1;\n" * 3
        + "  return (\n    <div />\n  );\n}\n"
        "const short = (a: number) => a + 1;\n"
        "export const useThing = <T,>(\n  value: T,\n): T => {\n  return value;\n};\n"
        "const NOT_A_FUNCTION = (1 + 2) * 3;\n",
        encoding="utf-8",
    )
    assert functions(module) == [("Long", 8), ("short", 1), ("useThing", 5)]
