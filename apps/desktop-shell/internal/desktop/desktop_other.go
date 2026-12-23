//go:build !windows && !linux

package desktop

import (
	"os/exec"
	"path/filepath"
)

// The stand-in for a system with no adapter of its own (macOS), so the window builds there.

// OpenFolder opens folder in the Finder.
func OpenFolder(folder string) error { return exec.Command("open", folder).Start() }

// showSelected shows file selected in the Finder.
func showSelected(file string) error { return exec.Command("open", "-R", file).Start() }

// MenuText is words as they are.
func MenuText(words string) string { return words }

// FilePattern is the endings as the file window's filter takes them.
func FilePattern(endings []string) string { return joined(endings) }

// Python is the bundled interpreter in the install folder, as a Unix Python lays it out.
func Python(install string) string { return filepath.Join(install, "runtime", "bin", "python3") }

// HasTray says whether the system shows tray icons.
func HasTray() bool { return true }
