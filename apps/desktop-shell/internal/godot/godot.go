// Package godot is what the window knows of a Godot project it is asked to show (--open, --find;
// the Godot addon asks): whether a folder is one, and where its game's page shows a file.
package godot

import (
	"encoding/json"
	"net/url"
	"os"
	"path/filepath"
	"strings"
)

// IsFolder says whether folder is there.
func IsFolder(folder string) bool {
	info, err := os.Stat(folder)
	return err == nil && info.IsDir()
}

// IsProject says whether folder holds project.godot, or is the smidja folder of one that does, as
// the server reads it (godot_project.project_of).
func IsProject(folder string) bool {
	if holds(folder) {
		return true
	}
	clean := filepath.Clean(folder)
	return filepath.Base(clean) == "smidja" && holds(filepath.Dir(clean))
}

func holds(folder string) bool {
	info, err := os.Stat(filepath.Join(folder, "project.godot"))
	return err == nil && info.Mode().IsRegular()
}

// Hash is the game page's place that finds file (res://...): its Godot tab. "" finds nothing.
func Hash(file string) string {
	if file == "" {
		return ""
	}
	// QueryEscape writes a space as +; %20 is a space to every reader.
	return "#/game?tab=godot&find=" + strings.ReplaceAll(url.QueryEscape(file), "+", "%20")
}

// Script moves the page at address (a game's, without a hash) to hash and has it hear so, asked
// twice for the same file too. It never loads a page: one that shows something else is left as it
// is, with whatever it has not saved.
func Script(address, hash string) string {
	at, err := json.Marshal(address)
	if err != nil {
		return ""
	}
	to, err := json.Marshal(hash)
	if err != nil {
		return ""
	}
	return "(() => { const at = new URL(" + string(at) + "), hash = " + string(to) + ";" +
		" if (location.origin !== at.origin || location.pathname !== at.pathname) return;" +
		" if (location.hash === hash) dispatchEvent(new HashChangeEvent(\"hashchange\"));" +
		" else location.hash = hash; })()"
}
