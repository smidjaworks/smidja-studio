package frame

import "testing"

func TestTheCaptionsAsksAreRead(t *testing.T) {
	for message, kind := range map[string]Kind{
		"window:minimise": Minimise,
		"window:maximise": Maximise,
		"window:close":    Close,
		"window:drag":     Drag,
	} {
		if got := Parse(message); got.Kind != kind || got.Edge != "" {
			t.Errorf("Parse(%q) = %+v, want %v", message, got, kind)
		}
	}
}

func TestAResizeNamesItsEdge(t *testing.T) {
	for edge, hit := range map[string]uintptr{
		"n": 12, "ne": 14, "e": 11, "se": 17, "s": 15, "sw": 16, "w": 10, "nw": 13,
	} {
		ask := Parse("window:resize:" + edge)
		if ask.Kind != Resize || ask.Edge != edge {
			t.Fatalf("Parse(resize:%s) = %+v", edge, ask)
		}
		if got, ok := ask.Hit(); !ok || got != hit {
			t.Errorf("%s: Hit() = %d, %v; want %d", edge, got, ok, hit)
		}
	}
}

func TestADragStartsFromTheCaption(t *testing.T) {
	if hit, ok := Parse("window:drag").Hit(); !ok || hit != 2 {
		t.Errorf("drag: Hit() = %d, %v; want HTCAPTION", hit, ok)
	}
	if _, ok := Parse("window:close").Hit(); ok {
		t.Error("close has no hit-test code")
	}
}

func TestAnythingElseIsNone(t *testing.T) {
	for _, message := range []string{
		"", "window:", "window:resize:", "window:resize:middle", "window:resize:n:s", "window:Minimise",
		"window:minimise ", "minimise", "unsaved:1", "open:window:close", "window:maximize",
	} {
		if got := Parse(message); got.Kind != None {
			t.Errorf("Parse(%q) = %+v, want None", message, got)
		}
	}
}

func TestWailsIsAskedForADragOrAResizeInItsOwnWords(t *testing.T) {
	for message, want := range map[string]string{
		"window:drag": "wails:drag", "window:resize:n": "wails:resize:n-resize",
		"window:resize:se": "wails:resize:se-resize", "window:resize:w": "wails:resize:w-resize",
	} {
		if got, ok := Parse(message).WailsMessage(); !ok || got != want {
			t.Errorf("%s: got %q, %v; want %q", message, got, ok, want)
		}
	}
	for _, message := range []string{"window:close", "window:maximise", "window:minimise", "nonsense"} {
		if got, ok := Parse(message).WailsMessage(); ok {
			t.Errorf("%s: got %q", message, got)
		}
	}
}
