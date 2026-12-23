package desktop

import (
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
)

// OpenFolder opens folder in Explorer.
func OpenFolder(folder string) error {
	return exec.Command("explorer.exe", folder).Start()
}

// showSelected opens file's folder in Explorer with file selected.
func showSelected(file string) error {
	command := exec.Command("explorer.exe")
	// Explorer reads /select, then the path in quotes; Go's own quoting puts them around both.
	command.SysProcAttr = &syscall.SysProcAttr{CmdLine: `explorer.exe /select,"` + file + `"`}
	return command.Start()
}

// MenuText keeps an & a plain & (Windows reads one as the next letter's shortcut).
func MenuText(words string) string { return strings.ReplaceAll(words, "&", "&&") }

// FilePattern is the endings as the file window's filter takes them; Windows reads them in any case.
func FilePattern(endings []string) string { return joined(endings) }

// Python is the bundled interpreter, with no console, in the install folder.
func Python(install string) string {
	return filepath.Join(install, "runtime", "pythonw.exe")
}

// HasTray says whether the system shows tray icons: Windows always does.
func HasTray() bool { return true }
