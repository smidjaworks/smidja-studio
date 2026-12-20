package placement

import (
	"os"
	"path/filepath"
	"testing"
)

func TestAPlaceIsKeptAndReadBack(t *testing.T) {
	home := t.TempDir()
	place := Place{Normal: Rect{Left: -1800, Top: 120, Right: -200, Bottom: 1020}, Maximised: true}
	if err := Remember(home, "", place); err != nil {
		t.Fatal(err)
	}
	got, ok := Remembered(home, "")
	if !ok || got != place {
		t.Fatalf("got %+v, %v; want %+v", got, ok, place)
	}
}

func TestNoPlaceOrABrokenOneIsNone(t *testing.T) {
	home := t.TempDir()
	if _, ok := Remembered(home, ""); ok {
		t.Fatal("a place where none was kept")
	}
	if err := os.WriteFile(filepath.Join(home, oneFile), []byte("{not json"), 0o644); err != nil {
		t.Fatal(err)
	}
	if _, ok := Remembered(home, ""); ok {
		t.Fatal("a place read from a broken file")
	}
}

func TestAnUnusablePlaceIsNeitherKeptNorRead(t *testing.T) {
	home := t.TempDir()
	for _, normal := range []Rect{{}, {Left: 0, Top: 0, Right: 100, Bottom: 100}, {Left: 0, Top: 0, Right: 90000, Bottom: 900}} {
		if err := Remember(home, "", Place{Normal: normal}); err != nil {
			t.Fatal(err)
		}
		if _, ok := Remembered(home, ""); ok {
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

func TestEachGameKeepsItsOwnPlace(t *testing.T) {
	home := t.TempDir()
	fox := Place{Normal: Rect{Left: 0, Top: 0, Right: 1440, Bottom: 900}}
	owl := Place{Normal: Rect{Left: 2000, Top: 100, Right: 3400, Bottom: 1000}, Maximised: true}
	games := Place{Normal: Rect{Left: 300, Top: 200, Right: 1500, Bottom: 1000}}
	for game, place := range map[string]Place{"fox": fox, "owl": owl, "": games} {
		if err := Remember(home, game, place); err != nil {
			t.Fatal(err)
		}
	}
	for game, want := range map[string]Place{"fox": fox, "owl": owl, "": games} {
		if got, ok := Remembered(home, game); !ok || got != want {
			t.Errorf("%q: got %+v %v, want %+v", game, got, ok, want)
		}
	}
	if _, ok := Remembered(home, "hare"); ok {
		t.Error("a place for a game never shown")
	}
}

func TestTheOneWindowsPlaceOfBeforeIsReadForAWindowWithNone(t *testing.T) {
	home := t.TempDir()
	before := `{"normal":{"left":10,"top":20,"right":1450,"bottom":920},"maximised":true}`
	if err := os.WriteFile(filepath.Join(home, oneFile), []byte(before), 0o644); err != nil {
		t.Fatal(err)
	}
	want := Place{Normal: Rect{Left: 10, Top: 20, Right: 1450, Bottom: 920}, Maximised: true}
	for _, game := range []string{"", "fox"} {
		if got, ok := Remembered(home, game); !ok || got != want {
			t.Errorf("%q: got %+v %v", game, got, ok)
		}
	}
	own := Place{Normal: Rect{Left: 0, Top: 0, Right: 1000, Bottom: 700}}
	if err := Remember(home, "fox", own); err != nil {
		t.Fatal(err)
	}
	if got, _ := Remembered(home, "fox"); got != own {
		t.Errorf("its own place: got %+v", got)
	}
}
