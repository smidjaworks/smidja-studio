// Package pick reads what the page asks of the system's own file window (lib/shell_pick.ts, posted
// through lib/shell.ts) and says the answer in the page's words:
//
//	pick:{"id":"3","title":"open a game","start":"C:\\games","files":["mp4","mov"],"kind":"videos"}
//
// Without `files` a folder is picked, else one file with one of those endings ("*" is
// any file). The answer is a `smidja:picked` event on the page's window, {id, path}, with an empty path when nothing was
// picked: the page is not one Wails served, so no Wails runtime is there to answer through.
package pick

import (
	"encoding/json"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

// Prefix is what every ask starts with.
const Prefix = "pick:"

// Ask is one question: a folder, or a file with one of the endings.
type Ask struct {
	ID    string   `json:"id"`
	Title string   `json:"title"`
	Start string   `json:"start"`
	Files []string `json:"files"`
	Kind  string   `json:"kind"`
}

var (
	idShape     = regexp.MustCompile(`^[0-9a-z-]{1,40}$`)
	endingShape = regexp.MustCompile(`^([0-9a-z]{1,10}|\*)$`)
)

// Parse reads a `pick:` message; false for anything that is not one.
func Parse(message string) (Ask, bool) {
	var ask Ask
	if !strings.HasPrefix(message, Prefix) || json.Unmarshal([]byte(message[len(Prefix):]), &ask) != nil {
		return Ask{}, false
	}
	if !idShape.MatchString(ask.ID) {
		return Ask{}, false
	}
	for _, ending := range ask.Files {
		if !endingShape.MatchString(ending) {
			return Ask{}, false
		}
	}
	return ask, true
}

// Folder says whether a folder is picked rather than a file.
func (a Ask) Folder() bool { return len(a.Files) == 0 }

// Filter is what the file window calls the files offered: "videos (mp4, mov)", or their kind alone
// when any file is.
func (a Ask) Filter() string {
	endings := strings.Join(a.Files, ", ")
	if endings == "*" {
		return a.Kind
	}
	return a.Kind + " (" + endings + ")"
}

// StartFolder is where the window opens: the folder the page is at, or the nearest one above it
// that is there (the path may be a file's, or half typed); "" leaves it to the system, which
// opens where it was last.
func (a Ask) StartFolder() string {
	if !filepath.IsAbs(a.Start) {
		return ""
	}
	for folder := filepath.Clean(a.Start); ; folder = filepath.Dir(folder) {
		if info, err := os.Stat(folder); err == nil && info.IsDir() {
			return folder
		}
		if filepath.Dir(folder) == folder {
			return ""
		}
	}
}

// Script is the JavaScript that hands the page the path picked. json.Marshal escapes <, > and the
// line separators, so a path is only ever a string in it.
func (a Ask) Script(path string) string {
	detail, _ := json.Marshal(map[string]string{"id": a.ID, "path": path})
	return `window.dispatchEvent(new CustomEvent("smidja:picked",{detail:` + string(detail) + `}))`
}
