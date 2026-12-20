"""The toaster itself (ui/banner.tsx): a second BannerProvider is mounted beside the page's,
from the page's own modules, and its toaster is driven straight from the test. One behaviour
per test."""

from __future__ import annotations

from playwright.sync_api import expect

MOUNT = """async () => {
  const { render, h } = await import("/vendor/preact.module.js");
  const { BannerProvider, useBanner } = await import("/ui/banner.js");
  const box = document.createElement("div");
  box.id = "toast-probe";
  document.body.append(box);
  function Probe() { window.toaster = useBanner(); return null; }
  render(h(BannerProvider, null, h(Probe, null)), box);
  window.closers = [];
}"""


def mounted(workbench, page):
    page.goto(f"{workbench.base}/")
    page.evaluate(MOUNT)
    page.wait_for_function("() => !!window.toaster")
    return page.locator("#toast-probe .toasts")


def show(page, call):
    """Runs `call` on the toaster (`t`) and keeps the close it answers."""
    page.evaluate(f"() => {{ const t = window.toaster; window.closers.push({call}); }}")


def test_each_kind_has_its_own_method_and_look(workbench, page):
    stack = mounted(workbench, page)
    show(page, 't.done("removed the deer")')
    show(page, 't.warn("ComfyUI is slow")')
    show(page, 't.error(new Error("could not save"))')
    expect(stack.locator(".toast.done", has_text="removed the deer")).to_be_visible()
    expect(stack.locator(".toast.warn", has_text="ComfyUI is slow")).to_be_visible()
    # The polite stack reads an error once: no alert of its own inside it.
    expect(stack.locator(".toast.error", has_text="could not save")).not_to_have_attribute(
        "role", "alert"
    )
    expect(stack).to_have_attribute("aria-live", "polite")


def test_the_older_call_still_shows_an_error_for_true(workbench, page):
    stack = mounted(workbench, page)
    show(page, 't("could not save", true)')
    show(page, 't("saved")')
    expect(stack.locator(".toast.error", has_text="could not save")).to_be_visible()
    expect(stack.locator(".toast.info", has_text="saved")).to_be_visible()


def test_a_key_changes_its_toast_in_place(workbench, page):
    stack = mounted(workbench, page)
    show(page, 't.error("server down", { key: "health" })')
    show(page, 't.done("server back", { key: "health" })')
    expect(stack.locator(".toast")).to_have_count(1)
    expect(stack.locator(".toast.done", has_text="server back")).to_be_visible()
    expect(stack.locator(".toast-count")).to_have_count(0)


def test_the_same_words_again_count_up_and_leave_with_their_last_holder(workbench, page):
    stack = mounted(workbench, page)
    show(page, 't.info("copied")')
    show(page, 't.info("copied")')
    toast = stack.locator(".toast", has_text="copied")
    expect(toast.locator(".toast-count")).to_have_text("×2")
    page.evaluate("() => window.closers[0]()")
    expect(toast).to_be_visible()  # the second caller still holds it
    page.evaluate("() => window.closers[1]()")
    expect(toast).to_have_count(0)


def test_a_close_takes_only_its_own_toast(workbench, page):
    stack = mounted(workbench, page)
    show(page, 't.info("first")')
    show(page, 't.info("second")')
    page.evaluate("() => window.closers[0]()")
    expect(stack.locator(".toast", has_text="first")).to_have_count(0)
    expect(stack.locator(".toast", has_text="second")).to_be_visible()


def test_news_leaves_by_itself_and_an_error_waits_for_its_x(workbench, page):
    stack = mounted(workbench, page)
    show(page, 't.done("written", { ms: 300 })')
    show(page, 't.error("refused")')
    expect(stack.locator(".toast", has_text="written")).to_have_count(0)
    error = stack.locator(".toast.error", has_text="refused")
    expect(error).to_be_visible()
    error.get_by_role("button", name="dismiss").click()
    expect(error).to_have_count(0)


def test_an_action_runs_and_closes_its_toast(workbench, page):
    stack = mounted(workbench, page)
    show(
        page,
        't.done("replaced 3 prompts", { action: { label: "undo", onClick: () => { window.undone = true; } } })',
    )
    toast = stack.locator(".toast", has_text="replaced 3 prompts")
    toast.get_by_role("button", name="undo").click()
    expect(toast).to_have_count(0)
    assert page.evaluate("() => window.undone") is True


def test_past_three_the_oldest_fold_into_more(workbench, page):
    stack = mounted(workbench, page)
    for n in range(4):
        show(page, f't.info("news {n}")')
    expect(stack.locator(".toast")).to_have_count(3)
    expect(stack.locator(".toast", has_text="news 0")).to_have_count(0)
    stack.get_by_role("button", name="+1 more · clear all").click()
    expect(stack.locator(".toast")).to_have_count(0)


def test_after_a_hover_the_toasts_leave_one_after_another(workbench, page):
    stack = mounted(workbench, page)
    show(page, 't.done("first", { ms: 1500 })')
    show(page, 't.done("second", { ms: 1500 })')
    toasts = stack.locator(".toast")
    toasts.first.hover()
    page.wait_for_timeout(1900)  # both have run out while the pointer is on them
    expect(toasts).to_have_count(2)
    page.mouse.move(0, 0)
    page.wait_for_timeout(1000)  # each is given a moment more once the pointer leaves
    expect(toasts).to_have_count(2)
    expect(toasts).to_have_count(1)
    expect(toasts).to_have_count(0)
