"""Whether ComfyUI answers: the page polls for it, and a render or a describe is refused at
once while it does not, instead of being put in line to fail."""

from conftest import FakeComfyClient, get_json, post_json


class Down(FakeComfyClient):
    down = True


def _prompts(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(workbench.base, "/prompts/save", {})


def test_health_says_comfyui_answers_with_its_host_and_version(workbench):
    health = get_json(workbench.base, "/comfy/health")

    assert health["ok"] is True and health["version"] == "0.3.99"
    assert health["host"].startswith("http") and isinstance(health["ms"], int)


def test_health_says_why_comfyui_does_not_answer(workbench):
    workbench.fakes.comfy = Down

    health = get_json(workbench.base, "/comfy/health")

    assert health["ok"] is False and "could not reach ComfyUI" in health["error"]["message"]


def test_an_answer_is_reused_for_a_few_seconds_unless_asked_again(workbench):
    asked = []

    class Counted(FakeComfyClient):
        def system_stats(self, timeout=None):
            asked.append(timeout)
            return super().system_stats(timeout)

    workbench.fakes.comfy = Counted
    get_json(workbench.base, "/comfy/health")
    get_json(workbench.base, "/comfy/health")
    assert len(asked) == 1 and asked[0] <= 5  # one short check, shared

    get_json(workbench.base, "/comfy/health?force=true")
    assert len(asked) == 2


def test_a_render_is_refused_at_once_and_nothing_is_put_in_line_while_comfyui_is_down(workbench):
    _prompts(workbench)
    workbench.fakes.comfy = Down

    status, data = post_json(
        workbench.base, "/renders", {"kind": "queue", "body": {"workflow": "flux.json"}}
    )
    assert status == 502 and "could not reach ComfyUI" in data["message"]

    status, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 502 and "could not reach ComfyUI" in data["message"]

    assert get_json(workbench.base, "/renders")["entries"] == []


def test_offline_the_panels_still_open_without_asking_for_node_info(workbench):
    class DownHangs(Down):
        def object_info(self):
            raise AssertionError("node info was asked of a ComfyUI that is down")

    workbench.fakes.comfy = DownHangs

    assert get_json(workbench.base, "/generate/compat") == {
        "live": False,
        "missing": {},
        "values": {},
    }
    assert get_json(workbench.base, "/generate/params?workflow=flux.json")["live"] is False
