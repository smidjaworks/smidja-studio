// Package frame reads what the page asks of the window's frame. The window has no Windows caption
// (it is frameless): the page's title bar is its caption, and the page asks for what a caption
// does (lib/window_frame.ts, posted through lib/shell.ts):
//
//	window:minimise   window:maximise (or restore, when maximised)   window:close
//	window:drag       a press on the caption that moved: the window follows the pointer
//	window:resize:<edge>   a press at the window's edge: n, ne, e, se, s, sw, w or nw
//
// A drag and a resize are the system's own, started as a press on the caption or on the border
// would start them, so the system's snapping and sizing work as for any window: on Windows
// WM_NCLBUTTONDOWN with the hit-test code Hit says (start_windows.go), elsewhere Wails' own
// `wails:drag` and `wails:resize:<edge>-resize` (WailsMessage, start_other.go), which start GTK's.
package frame

import "strings"

// Kind is what is asked.
type Kind int

const (
	None Kind = iota
	Minimise
	Maximise // maximise, or restore when maximised
	Close
	Drag
	Resize
)

// Ask is one message read: what is asked, and for a resize, the edge.
type Ask struct {
	Kind Kind
	Edge string
}

// The prefix every frame message starts with.
const Prefix = "window:"

var plain = map[string]Kind{
	"minimise": Minimise,
	"maximise": Maximise,
	"close":    Close,
	"drag":     Drag,
}

// The hit-test codes (winuser.h) a press on the caption or an edge is.
const (
	htCaption     = 2
	htLeft        = 10
	htRight       = 11
	htTop         = 12
	htTopLeft     = 13
	htTopRight    = 14
	htBottom      = 15
	htBottomLeft  = 16
	htBottomRight = 17
)

var edges = map[string]uintptr{
	"n": htTop, "ne": htTopRight, "e": htRight, "se": htBottomRight,
	"s": htBottom, "sw": htBottomLeft, "w": htLeft, "nw": htTopLeft,
}

// Parse reads a message; anything that is not a frame message, or not one of its asks, is None.
func Parse(message string) Ask {
	said, ok := strings.CutPrefix(message, Prefix)
	if !ok {
		return Ask{}
	}
	if kind, ok := plain[said]; ok {
		return Ask{Kind: kind}
	}
	if edge, ok := strings.CutPrefix(said, "resize:"); ok {
		if _, known := edges[edge]; known {
			return Ask{Kind: Resize, Edge: edge}
		}
	}
	return Ask{}
}

// Hit is the hit-test code a drag or a resize starts from, and false for any other ask.
func (a Ask) Hit() (uintptr, bool) {
	switch a.Kind {
	case Drag:
		return htCaption, true
	case Resize:
		return edges[a.Edge], true
	}
	return 0, false
}

// WailsMessage is the message Wails' own runtime posts for a drag (`wails:drag`) or a resize
// (`wails:resize:<edge>-resize`, the edge as a CSS cursor names it), and false for any other ask.
func (a Ask) WailsMessage() (string, bool) {
	switch a.Kind {
	case Drag:
		return "wails:drag", true
	case Resize:
		return "wails:resize:" + a.Edge + "-resize", true
	}
	return "", false
}
