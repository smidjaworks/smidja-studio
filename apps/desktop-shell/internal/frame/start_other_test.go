//go:build !windows

package frame

import "testing"

type heard struct{ messages []string }

func (h *heard) HandleMessage(message string) { h.messages = append(h.messages, message) }

func TestADragOrAResizeIsHandedToWails(t *testing.T) {
	window := &heard{}
	for _, message := range []string{"window:drag", "window:resize:nw", "window:close", "window:minimise", "nonsense"} {
		Parse(message).Start(window)
	}
	if len(window.messages) != 2 || window.messages[0] != "wails:drag" || window.messages[1] != "wails:resize:nw-resize" {
		t.Fatalf("got %q", window.messages)
	}
}
