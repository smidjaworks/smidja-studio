package placement

import (
	"os"
	"path/filepath"
	"testing"
)

func TestAPlaceIsKeptAndReadBack(t *testing.T) {
	home := t.TempDir()
	place := Place{Normal: Rect{Left: -1800, Top: 120, Right: -200, Bottom: 1020}, Maximised: true}
	if err := Remember(home, place); err != nil {
		t.Fatal(err)
	}
	got, ok := Remembered(home)
	if !ok || got != place {
		t.Fatalf("got %+v, %v; want %+v", got, ok, place)
	}
}

func TestNoPlaceOrABrokenOneIsNone(t *testing.T) {
	home := t.TempDir()
	if _, ok := Remembered(home); ok {
		t.Fatal("a place where none was kept")
	}
	if err := os.WriteFile(filepath.Join(home, file), []byte("{not json"), 0o644); err != nil {
		t.Fatal(err)
	}
	if _, ok := Remembered(home); ok {
		t.Fatal("a place read from a broken file")
	}
}

func TestAnUnusablePlaceIsNeitherKeptNorRead(t *testing.T) {
	home := t.TempDir()
	for _, normal := range []Rect{{}, {Left: 0, Top: 0, Right: 100, Bottom: 100}, {Left: 0, Top: 0, Right: 90000, Bottom: 900}} {
		if err := Remember(home, Place{Normal: normal}); err != nil {
			t.Fatal(err)
		}
		if _, ok := Remembered(home); ok {
			t.Fatalf("%+v was kept", normal)
		}
	}
}

func TestTheGripIsTheTitleBarsTopInsetFromTheCorners(t *testing.T) {
	got := Rect{Left: 100, Top: 50, Right: 1540, Bottom: 950}.Grip()
	want := Rect{Left: 148, Top: 50, Right: 1492, Bottom: 82}
	if got != want {
		t.Fatalf("got %+v, want %+v", got, want)
	}
}
