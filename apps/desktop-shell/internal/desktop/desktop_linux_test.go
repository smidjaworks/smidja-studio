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

func TestAnUnderscoreInAMenuIsAPlainOne(t *testing.T) {
	if got := MenuText("fox_run & hound"); got != "fox__run & hound" {
		t.Fatalf("got %q", got)
	}
}

func TestAFilterTakesAnEndingInEitherCase(t *testing.T) {
	if got := FilePattern([]string{"mp4", "mov"}); got != "*.mp4;*.MP4;*.mov;*.MOV" {
		t.Fatalf("got %q", got)
	}
	if got := FilePattern([]string{AnyFile}); got != "*" {
		t.Fatalf("got %q", got)
	}
}

func TestWithNoSessionBusAFileIsNotShownSelected(t *testing.T) {
	t.Setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent/smidja-test-bus")
	if showItem("/games/fox run/a,b.png") == nil {
		t.Fatal("shown with no bus to ask")
	}
}

func TestWithNoSessionBusThereIsNoTray(t *testing.T) {
	t.Setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent/smidja-test-bus")
	if HasTray() {
		t.Fatal("a tray was found with no bus to ask")
	}
}
