package desktop

import (
	"path/filepath"
	"testing"
)

func TestTheBundledPythonHasNoConsole(t *testing.T) {
	if got, want := Python("C:/Apps/Smidja Studio"), filepath.Join("C:/Apps/Smidja Studio", "runtime", "pythonw.exe"); got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestAnAmpersandInAMenuStaysAnAmpersand(t *testing.T) {
	if got := MenuText("fox & hound"); got != "fox && hound" {
		t.Fatalf("got %q", got)
	}
}

func TestWindowsAlwaysHasATray(t *testing.T) {
	if !HasTray() {
		t.Fatal("no tray")
	}
}

func TestAFilterTakesTheEndingsAsTheyAre(t *testing.T) {
	if got := FilePattern([]string{"mp4", "mov"}); got != "*.mp4;*.mov" {
		t.Fatalf("got %q", got)
	}
}
