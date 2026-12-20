//go:build !windows

package desktop

import (
	"path/filepath"
	"testing"
)

func TestTheBundledPythonIsInRuntimeBin(t *testing.T) {
	if got, want := Python("/opt/smidja-studio"), filepath.Join("/opt/smidja-studio", "runtime", "bin", "python3"); got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestMenuWordsStayAsTheyAre(t *testing.T) {
	if got := MenuText("fox & hound"); got != "fox & hound" {
		t.Fatalf("got %q", got)
	}
}

func TestWithNoSessionBusThereIsNoTray(t *testing.T) {
	t.Setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent/smidja-test-bus")
	if HasTray() {
		t.Fatal("a tray was found with no bus to ask")
	}
}
