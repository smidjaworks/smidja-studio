// Package desktop is what the window asks of the operating system outside its own window: a folder
// opened in the system's file browser, a file shown selected there, a menu's words, a file window's
// filter, where the bundled Python is. Each system answers in its own file, desktop_windows.go and
// desktop_linux.go, chosen when built; desktop_other.go stands in elsewhere (docs/adr/0010).
package desktop

import (
	"os"
	"path/filepath"
	"strings"
)

// AnyFile, as an ending, is every file: a Linux program has no ending to be told by.
const AnyFile = "*"

// pattern is one ending as a filter writes it.
func pattern(ending string) string {
	if ending == AnyFile {
		return AnyFile
	}
	return "*." + ending
}

// joined is the endings as one filter: "*.mp4;*.mov".
func joined(endings []string) string {
	patterns := make([]string, len(endings))
	for i, ending := range endings {
		patterns[i] = pattern(ending)
	}
	return strings.Join(patterns, ";")
}

// Reveal shows file selected in the system's file browser; its folder when there is no file yet.
func Reveal(file string) error {
	if _, err := os.Stat(file); err != nil {
		return OpenFolder(filepath.Dir(file))
	}
	return showSelected(file)
}
