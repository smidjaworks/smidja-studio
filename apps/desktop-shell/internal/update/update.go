// Package update starts the setup an update downloaded, once the server has asked for it.
//
// The server downloads the new setup into <home>\updates\, names it in updates\pending.txt and
// exits with ExitCode (asset_workbench.services.updates.EXIT_UPDATE). The window then starts that
// setup, quiet and told to start Smidja Studio again, and quits. The setup has to outlive the app
// it replaces, which a child of the server cannot do inside the job that kills it with the window.
//
// The setup is Windows' (Inno Setup): Pending and Command only read and say it, on any system, and
// Start (start_windows.go) runs it. Elsewhere Start refuses, until Linux support comes
// (docs/adr/0010).
package update

import (
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

// ExitCode is the server's way of asking for the pending setup (services/updates.py).
const ExitCode = 75

// setupPrefix is what every setup's file name starts with (installer/build.ps1).
const setupPrefix = "SmidjaStudio-Setup-"

// ErrNoSetup says updates\pending.txt is missing or names no setup this will start.
var ErrNoSetup = errors.New("the update names no setup this will start")

// Pending reads and removes updates\pending.txt, and answers the setup it names: only a plain
// SmidjaStudio-Setup-*.exe in updates\, nothing that could reach outside it or add an argument.
func Pending(home string) (string, error) {
	folder := filepath.Join(home, "updates")
	pending := filepath.Join(folder, "pending.txt")
	raw, err := os.ReadFile(pending)
	if err != nil {
		return "", ErrNoSetup
	}
	_ = os.Remove(pending)
	name, _, _ := strings.Cut(string(raw), "\n")
	name = strings.TrimSuffix(name, "\r")
	if !plainSetupName(name) {
		return "", ErrNoSetup
	}
	return filepath.Join(folder, name), nil
}

func plainSetupName(name string) bool {
	if len(name) > 127 || !strings.HasPrefix(name, setupPrefix) || !strings.HasSuffix(name, ".exe") {
		return false
	}
	if strings.Contains(name, "..") {
		return false
	}
	for _, c := range name {
		plain := (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ||
			c == '.' || c == '-' || c == '_' || c == '+'
		if !plain {
			return false
		}
	}
	return true
}

// Command is the setup run quiet, closing the running copy and starting the app again after it
// (asset-workbench.iss reads /relaunch=yes), with its log beside it.
func Command(setup string) *exec.Cmd {
	command := exec.Command(setup,
		"/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/relaunch=yes",
		"/LOG="+setup+".log")
	command.Dir = filepath.Dir(setup)
	return command
}
