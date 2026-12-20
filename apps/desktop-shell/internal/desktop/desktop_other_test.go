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
