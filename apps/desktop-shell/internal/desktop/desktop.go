// Package desktop is what the window asks of the operating system outside its own window: a folder
// opened in the system's file browser, a file shown selected there, a menu's words, where the
// bundled Python is. Each has a desktop_windows.go and a desktop_other.go form, chosen when built;
// the other one is a stand-in until Linux support comes (docs/adr/0010).
package desktop

import (
	"os"
	"path/filepath"
)

// Reveal shows file selected in the system's file browser; its folder when there is no file yet.
func Reveal(file string) error {
	if _, err := os.Stat(file); err != nil {
		return OpenFolder(filepath.Dir(file))
	}
	return showSelected(file)
}
