//go:build !windows

package desktop

import (
	"os/exec"
	"path/filepath"
)

// Linux support comes later (docs/adr/0010): these are the plain freedesktop forms, so the window
// builds and does something sensible, not yet checked on a Linux desktop.

// OpenFolder opens folder in the desktop's file browser.
func OpenFolder(folder string) error {
	return exec.Command("xdg-open", folder).Start()
}

// showSelected opens file's folder: xdg-open cannot select a file in it.
func showSelected(file string) error {
	return OpenFolder(filepath.Dir(file))
}

// MenuText is words as they are: the tray's menu reads no shortcut letters there yet.
func MenuText(words string) string { return words }

// Python is the bundled interpreter in the install folder, as a Unix Python lays it out.
func Python(install string) string {
	return filepath.Join(install, "runtime", "bin", "python3")
}
