package traystate

import "testing"

func ptr[T any](v T) *T { return &v }

func rendering(done, total int, more ...Entry) *Line {
	entries := append([]Entry{{ID: "r1", Label: "fox girl run", State: "running"}}, more...)
	return &Line{Running: ptr("r1"), Entries: entries, Progress: &Progress{Done: done, Total: ptr(total)}}
}

func TestNothingRunningIsQuiet(t *testing.T) {
	var w Watch
	for _, line := range []*Line{nil, {}, {Entries: []Entry{{ID: "a", State: "done"}, {ID: "b", State: "stopped"}}}} {
		if got := w.Read("", line); got != (State{Tone: Quiet, Words: "nothing running"}) {
			t.Errorf("%+v: got %+v", line, got)
		}
	}
}

func TestARenderRunningSaysHowFarItIs(t *testing.T) {
	var w Watch
	got := w.Read("a render is running", rendering(3, 12))
	if got != (State{Tone: Working, Words: "rendering 3 of 12 · fox girl run", Line: Pause}) {
		t.Errorf("got %+v", got)
	}
	got = w.Read("a render is running", rendering(3, 12, Entry{ID: "r2", State: "waiting"}, Entry{ID: "r3", State: "waiting"}))
	if got.Words != "rendering 3 of 12 · fox girl run · 2 waiting" {
		t.Errorf("got %q", got.Words)
	}
	line := rendering(0, 0)
	line.Progress.Total = nil
	if got := w.Read("", line); got.Words != "rendering · fox girl run" {
		t.Errorf("no total yet: got %q", got.Words)
	}
}

func TestOtherWorkIsSaidInTheServersWords(t *testing.T) {
	var w Watch
	got := w.Read("a refine loop is running", nil)
	if got != (State{Tone: Working, Words: "a refine loop is running"}) {
		t.Errorf("got %+v", got)
	}
}

func TestAPausedLineWaitsForThePerson(t *testing.T) {
	var w Watch
	line := rendering(3, 12, Entry{ID: "r2", State: "waiting"})
	line.Paused = true
	got := w.Read("a render is running", line)
	if got != (State{Tone: Waiting, Words: "render line paused · 2 renders left", Line: Resume}) {
		t.Errorf("got %+v", got)
	}
	restarted := &Line{Paused: true, Reason: ptr("restarted"), Entries: []Entry{{ID: "r1", State: "interrupted"}}}
	if got := w.Read("", restarted); got.Words != "render line paused after a restart · 1 render left" || got.Tone != Waiting {
		t.Errorf("restarted: got %+v", got)
	}
	comfy := &Line{Paused: true, Reason: ptr("comfy"), Entries: []Entry{{ID: "r1", State: "waiting"}}}
	if got := w.Read("", comfy); got.Words != "ComfyUI is not answering · render line paused · 1 render left" {
		t.Errorf("comfy: got %+v", got)
	}
}

func TestAHeldPromptOrComfyUIAwayIsAmber(t *testing.T) {
	var w Watch
	held := rendering(3, 12)
	held.Progress.Held = []int{1}
	if got := w.Read("", held); got.Tone != Waiting || got.Words != "rendering 3 of 12 · fox girl run · held" {
		t.Errorf("held: got %+v", got)
	}
	away := rendering(3, 12)
	away.Progress.WaitingForComfy = true
	if got := w.Read("", away); got.Tone != Waiting || got.Words != "waiting for ComfyUI · fox girl run" {
		t.Errorf("away: got %+v", got)
	}
}

func TestRendersOnlyWaitingAreWork(t *testing.T) {
	var w Watch
	line := &Line{Entries: []Entry{{ID: "a", State: "waiting"}, {ID: "b", State: "waiting"}}}
	if got := w.Read("", line); got != (State{Tone: Working, Words: "2 renders wait", Line: Pause}) {
		t.Errorf("got %+v", got)
	}
}

func TestAFailureIsRedUntilThePersonLooks(t *testing.T) {
	var w Watch
	old := Entry{ID: "old", Label: "yesterday", State: "failed"}
	if got := w.Read("", &Line{Entries: []Entry{old}}); got.Tone != Quiet {
		t.Fatalf("a failure from before the tray looked is news: %+v", got)
	}
	failed := &Line{Entries: []Entry{old, {ID: "new", Label: "fox girl run", State: "failed"}}}
	got := w.Read("", failed)
	if got != (State{Tone: Failed, Words: "a render failed · fox girl run"}) {
		t.Fatalf("got %+v", got)
	}
	if got := w.Read("a render is running", rendering(1, 4, failed.Entries...)); got.Tone != Failed || got.Line != Pause {
		t.Errorf("a render running after it hides the failure: %+v", got)
	}
	if !w.Seen() || w.Seen() {
		t.Error("Seen does not say a failure was news once")
	}
	if got := w.Read("", failed); got.Tone != Quiet {
		t.Errorf("still red once seen: %+v", got)
	}
}

func TestAFailureWithoutALabelIsNamedStill(t *testing.T) {
	var w Watch
	w.Read("", nil)
	if got := w.Read("", &Line{Entries: []Entry{{ID: "x", State: "failed"}}}); got.Words != "a render failed · rendering" {
		t.Errorf("got %q", got.Words)
	}
}

func TestALongLabelIsCut(t *testing.T) {
	label := labelOf(Entry{Label: "a fox girl walking left in the meadow at dusk, sixteen frames"})
	if n := len([]rune(label)); n > LabelLimit || n < LabelLimit-2 || label[len(label)-len("…"):] != "…" {
		t.Errorf("got %q", label)
	}
}
