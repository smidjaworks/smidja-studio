// Package traystate is what the tray says of the server: a tone for its icon's dot and a line of
// words for its menu, read every few seconds from `GET /busy` (anything running in any open game)
// and `GET /renders` (the open game's render line, as the page's jobs pill reads it).
//
// The tones, strongest first: failed (a render failed since the tray last looked, until the person
// opens the window; or the server could not start), waiting for you (the render line paused with
// something left in it, a prompt held, ComfyUI not answering), working (a render running or
// waiting, or anything else `/busy` names), and quiet (nothing).
package traystate

import (
	"fmt"
	"strings"
	"sync"
)

// Tone is the dot the icon wears.
type Tone int

const (
	Quiet   Tone = iota // the plain icon
	Working             // green
	Waiting             // amber: paused, or waiting for the person
	Failed              // red
)

// Line is the part of `GET /renders` the tray reads (schemas/workbench-api, RenderLine).
type Line struct {
	Paused   bool      `json:"paused"`
	Reason   *string   `json:"reason"`
	Running  *string   `json:"running"`
	Entries  []Entry   `json:"entries"`
	Progress *Progress `json:"progress"`
}

// Entry is one render in the line.
type Entry struct {
	ID    string `json:"id"`
	Label string `json:"label"`
	State string `json:"state"`
}

// Progress is the running render's own progress.
type Progress struct {
	Done            int   `json:"done"`
	Total           *int  `json:"total"`
	Paused          bool  `json:"paused"`
	Held            []int `json:"held"`
	WaitingForComfy bool  `json:"waiting_for_comfy"`
}

// Control is what the menu's render line item does, if it is there.
type Control int

const (
	NoControl Control = iota
	Pause
	Resume
)

// State is what the tray shows. Restart offers *Restart the server* (NotAnswering).
type State struct {
	Tone    Tone
	Words   string
	Line    Control
	Restart bool
}

// Starting and CouldNotStart are the tray before the server answers, and when it never did.
var (
	Starting      = State{Tone: Quiet, Words: "starting…"}
	CouldNotStart = State{Tone: Failed, Words: "could not start"}
)

// Watch reads the server's answers into a State, and remembers which failed renders the person
// has been shown.
type Watch struct {
	mu     sync.Mutex
	read   bool            // a first answer was read: what failed before it is not news
	known  map[string]bool // the failed renders already counted
	unseen string          // the label of the last render that failed since the person looked
}

// Seen says the person has looked (the window was opened): a failure stops being news. It
// answers whether one was.
func (w *Watch) Seen() bool {
	w.mu.Lock()
	defer w.mu.Unlock()
	was := w.unseen != ""
	w.unseen = ""
	return was
}

// Read is the state from what `/busy` said (busy, "" for nothing) and the render line (nil when
// no game is open or it could not be read).
func (w *Watch) Read(busy string, line *Line) State {
	failed := w.failures(line)
	control := controlOf(line)
	if failed != "" {
		return State{Tone: Failed, Words: "a render failed · " + failed, Line: control}
	}
	if line != nil {
		if state, ok := ofLine(*line); ok {
			state.Line = control
			return state
		}
	}
	if busy != "" {
		return State{Tone: Working, Words: busy, Line: control}
	}
	return State{Tone: Quiet, Words: "nothing running", Line: control}
}

// failures notes the renders that failed since the last reading and answers the label of the
// last one not yet seen, or "".
func (w *Watch) failures(line *Line) string {
	w.mu.Lock()
	defer w.mu.Unlock()
	if w.known == nil {
		w.known = map[string]bool{}
	}
	if line != nil {
		for _, e := range line.Entries {
			if e.State != "failed" || w.known[e.ID] {
				continue
			}
			w.known[e.ID] = true
			if w.read {
				w.unseen = labelOf(e)
			}
		}
	}
	w.read = true
	return w.unseen
}

// LabelLimit is how many characters of a render's label the menu says.
const LabelLimit = 40

func labelOf(e Entry) string {
	label := []rune(strings.TrimSpace(e.Label))
	switch {
	case len(label) == 0:
		return "rendering"
	case len(label) > LabelLimit:
		return strings.TrimSpace(string(label[:LabelLimit-1])) + "…"
	}
	return string(label)
}

// left counts the renders still to do: running, waiting their turn, or stopped by a restart.
func left(line Line) (running *Entry, waiting int) {
	for i, e := range line.Entries {
		switch e.State {
		case "running":
			running = &line.Entries[i]
		case "waiting", "interrupted":
			waiting++
		}
	}
	return running, waiting
}

// ofLine is the state the render line gives, or false when it holds nothing to do.
func ofLine(line Line) (State, bool) {
	running, waiting := left(line)
	if running == nil && waiting == 0 {
		return State{}, false
	}
	if line.Paused {
		return State{Tone: Waiting, Words: pausedWords(line, running, waiting)}, true
	}
	if running == nil {
		return State{Tone: Working, Words: plural(waiting, "render waits", "renders wait")}, true
	}
	words := renderingWords(running, line.Progress) + waitingWords(waiting)
	if p := line.Progress; p != nil && p.WaitingForComfy {
		return State{Tone: Waiting, Words: "waiting for ComfyUI · " + labelOf(*running)}, true
	}
	if p := line.Progress; p != nil && (p.Paused || len(p.Held) > 0) {
		return State{Tone: Waiting, Words: words + " · held"}, true
	}
	return State{Tone: Working, Words: words}, true
}

// renderingWords is "rendering 3 of 12 · fox girl run", or without the count while it is unknown.
func renderingWords(running *Entry, progress *Progress) string {
	if progress != nil && progress.Total != nil && *progress.Total > 0 {
		return fmt.Sprintf("rendering %d of %d · %s", progress.Done, *progress.Total, labelOf(*running))
	}
	return "rendering · " + labelOf(*running)
}

func waitingWords(waiting int) string {
	if waiting == 0 {
		return ""
	}
	return fmt.Sprintf(" · %d waiting", waiting)
}

func pausedWords(line Line, running *Entry, waiting int) string {
	reason := "render line paused"
	if line.Reason != nil {
		switch *line.Reason {
		case "comfy":
			reason = "ComfyUI is not answering · render line paused"
		case "restarted":
			reason = "render line paused after a restart"
		}
	}
	count := waiting
	if running != nil {
		count++
	}
	return reason + " · " + plural(count, "render left", "renders left")
}

func plural(n int, one, many string) string {
	if n == 1 {
		return "1 " + one
	}
	return fmt.Sprintf("%d %s", n, many)
}

// controlOf is the menu's render line item: pause while renders run or wait, resume while the
// line is paused with renders left, nothing otherwise.
func controlOf(line *Line) Control {
	if line == nil {
		return NoControl
	}
	running, waiting := left(*line)
	switch {
	case running == nil && waiting == 0:
		return NoControl
	case line.Paused:
		return Resume
	default:
		return Pause
	}
}
