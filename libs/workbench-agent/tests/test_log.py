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


def test_the_chat_so_far_is_its_last_words_only():
    messages = [you("first"), said(Turn("one")), you("second"), said(Turn("")), you("third")]
    assert history(messages, sent=4) == [
        {"role": "assistant", "content": "one"},
        {"role": "user", "content": "second"},
        {"role": "user", "content": "third"},
    ]


def test_the_history_says_what_a_turns_calls_were():
    calls = [
        {"tool": "web_search", "args": {"query": "moon  foxes", "results": 5}, "status": "done"},
        {"tool": "add_note", "args": {"text": "# Fox"}, "status": "done", "result": {"id": "ab12"}},
        {"tool": "remove", "args": {"ids": ["zz"]}, "status": "refused"},
        {"tool": "read_board", "args": {}, "status": "failed"},
    ]
    messages = [you("look it up"), {"role": "model", "text": "", "calls": calls}]
    assert history(messages) == [
        {"role": "user", "content": "look it up"},
        {
            "role": "assistant",
            "content": '(calls: web_search "moon foxes"; add_note "# Fox" -> ab12; remove refused; '
            "read_board failed)",
        },
    ]
