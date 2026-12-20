//go:build !windows

package trayicon

import (
	"bytes"
	"testing"
)

func TestTheTrayHereTakesOnePNG(t *testing.T) {
	picture := System(icon(t, 16, 32, 64, 256))
	if !bytes.HasPrefix(picture, []byte("\x89PNG")) {
		t.Fatal("not a PNG")
	}
	if got := decoded(t, picture).Bounds().Dx(); got != 64 {
		t.Errorf("got %d wide, want 64", got)
	}
	dotted, err := DottedSystem(picture, Warn)
	if err != nil || !bytes.HasPrefix(dotted, []byte("\x89PNG")) {
		t.Fatalf("dotted: %v", err)
	}
	if System(nil) != nil || System([]byte("not an icon")) != nil {
		t.Error("no icon gave a picture")
	}
}
