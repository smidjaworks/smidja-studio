package trayicon

import (
	"bytes"
	"testing"
)

func TestWindowsTakesTheIcoAsItIs(t *testing.T) {
	ico := icon(t, 16, 32)
	if !bytes.Equal(System(ico), ico) {
		t.Fatal("the .ico was changed")
	}
	dotted, err := DottedSystem(ico, Ok)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := read(dotted); err != nil {
		t.Fatalf("the dotted icon is no .ico: %v", err)
	}
}
