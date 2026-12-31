"""The chat kept: its last messages, what else the host keeps beside them, one turn at a time per
key, and the chat as a model reads it again."""

from __future__ import annotations

from workbench_agent import ChatLog, Turn, history, said, you


class Memory:
    def __init__(self) -> None:
        self.kept: dict[str, dict] = {}

    def read(self, key: str) -> dict:
        return dict(self.kept.get(key, {}))

    def write(self, key: str, value: dict) -> None:
        self.kept[key] = value


def test_a_chat_never_written_is_empty():
    assert ChatLog(Memory()).read("1") == {"messages": []}


def test_a_chat_keeps_its_last_messages_and_what_else_the_host_wrote():
    log = ChatLog(Memory(), kept=2)
    lines = [you(f"line {n}") for n in range(3)]
    kept = log.write("1", {"ask_first": True, "messages": lines})
    assert [m["text"] for m in kept["messages"]] == ["line 1", "line 2"]
    assert log.read("1") == kept and kept["ask_first"] is True
    assert log.read("2") == {"messages": []}


def test_what_was_kept_badly_reads_as_no_messages():
    store = Memory()
    store.write("1", {"messages": "not a list"})
    store.write("2", {"messages": [{"role": "you", "text": "kept"}, "not a message"]})
    log = ChatLog(store)
    assert log.read("1")["messages"] == []
    assert log.read("2")["messages"] == [{"role": "you", "text": "kept"}]


def test_each_key_has_its_own_turn_lock():
    log = ChatLog(Memory())
    assert log.turn_lock("1") is log.turn_lock("1")
    assert log.turn_lock("1") is not log.turn_lock("2")
    assert log.turn_lock("1").acquire(blocking=False)
    assert not log.turn_lock("1").acquire(blocking=False)


def test_a_persons_line_keeps_what_the_host_adds():
    line = you("group these", reads=["a", "b"])
    assert (line["role"], line["text"], line["reads"]) == ("you", "group these", ["a", "b"])
    assert isinstance(line["at"], int)


def test_a_turn_is_kept_with_why_it_ended_early():
    row = {"id": "c1", "tool": "add", "args": {}, "status": "done", "result": {}}
    plain = said(Turn("Done.", [row]))
    assert (plain["role"], plain["text"], plain["calls"]) == ("model", "Done.", [row])
    assert "stopped" not in plain and "limited" not in plain and "error" not in plain
    early = said(Turn("", [], stopped=True, limited=True), {"code": "upstream.llm"})
    assert early["stopped"] is True and early["limited"] is True
    assert early["error"] == {"code": "upstream.llm"}


def test_the_chat_so_far_is_its_last_words_from_a_persons_line_on():
    messages = [you("first"), said(Turn("one")), you("second"), said(Turn("")), you("third")]
    assert history(messages, sent=4) == [
        {"role": "user", "content": "second"},
        {"role": "user", "content": "third"},
    ]


def test_the_history_carries_a_turns_calls_apart_from_its_words():
    failed = {"code": "agent.tool_failed", "message": "it broke"}
    calls = [
        {
            "id": "c1",
            "tool": "web_search",
            "args": {"query": "moon foxes", "results": 5},
            "status": "done",
            "result": {"found": ["a page"]},
        },
        {
            "id": "c2",
            "tool": "add_note",
            "args": {"text": "# Fox"},
            "status": "done",
            "result": {"id": "ab12", "rev": 4},
        },
        {"id": "c3", "tool": "read_board", "args": {}, "status": "failed", "error": failed},
    ]
    messages = [you("look it up"), {"role": "model", "text": "Found it.", "calls": calls}]
    _, answered = history(messages)
    assert answered["content"] == "Found it."
    searched, added, read = answered["calls"]
    assert searched["args"] == {"query": "moon foxes", "results": 5} and "result" not in searched
    assert added["result"] == {"id": "ab12"}
    assert read["status"] == "failed" and read["error"] == failed


def test_the_history_cuts_a_calls_long_arguments():
    call = {"id": "c1", "tool": "draw", "args": {"text": "x" * 900, "points": [[1, 2]] * 90}}
    _, answered = history([you("draw"), {"role": "model", "text": "", "calls": [call]}])
    [told] = answered["calls"]
    assert told["args"] == {"text": "x" * 300 + "…", "points": [[1, 2]] * 12}
