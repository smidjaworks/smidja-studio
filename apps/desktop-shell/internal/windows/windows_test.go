package windows

import (
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

func TestAGamesWindowIsFoundByItsGame(t *testing.T) {
	w := New()
	w.Add("games", Games)
	w.Add("w1", "fox")
	if got, ok := w.Of("fox"); !ok || got != "w1" {
		t.Fatalf("fox: %q %v", got, ok)
	}
	if got, ok := w.Of(Games); !ok || got != "games" {
		t.Fatalf("games window: %q %v", got, ok)
	}
	if _, ok := w.Of("owl"); ok {
		t.Fatal("a window for a game none shows")
	}
}

func TestTheLastInFrontIsTheOneFocusedLast(t *testing.T) {
	w := New()
	w.Add("games", Games)
	w.Add("w1", "fox")
	w.Add("w2", "owl")
	w.Front("w1")
	if got, _ := w.Last(); got != "w1" {
		t.Fatalf("last: %q", got)
	}
	w.Front("gone") // not recorded: nothing changes
	if got, _ := w.Last(); got != "w1" {
		t.Fatalf("last after an unknown window: %q", got)
	}
}

func TestHereLoadsTheGameInTheWindowThatAsked(t *testing.T) {
	w := New()
	w.Add("games", Games)
	show, load := w.Here("games", "fox")
	if show != "games" || !load {
		t.Fatalf("got %q %v", show, load)
	}
	if game, _ := w.Game("games"); game != "fox" {
		t.Fatalf("the record did not move: %q", game)
	}
	if _, ok := w.Of(Games); ok {
		t.Fatal("the games window is still recorded")
	}
}

func TestHereForAGameWithAWindowShowsThatWindow(t *testing.T) {
	w := New()
	w.Add("w1", "fox")
	w.Add("w2", "owl")
	show, load := w.Here("w2", "fox")
	if show != "w1" || load {
		t.Fatalf("got %q %v", show, load)
	}
	if game, _ := w.Game("w2"); game != "owl" {
		t.Fatalf("the asking window moved to %q", game)
	}
	if show, load := w.Here("w1", "fox"); show != "w1" || load {
		t.Fatalf("its own game: %q %v", show, load)
	}
	if show, load := w.Here("nobody", "fox"); show != "" || load {
		t.Fatalf("an unknown window: %q %v", show, load)
	}
}

func TestClosingAGameWindowLetsTheGameGoWhenNoOtherShowsIt(t *testing.T) {
	w := New()
	w.Add("w1", "fox")
	w.Add("w2", "fox") // a browser-like twin, recorded all the same
	w.Add("w3", "owl")
	if release, after := w.Closed("w1", false); release != "" || after != Nothing {
		t.Fatalf("w1: %q %v", release, after)
	}
	if release, after := w.Closed("w2", false); release != "fox" || after != Nothing {
		t.Fatalf("w2: %q %v", release, after)
	}
}

func TestClosingTheLastGameWindowShowsTheGamesOrHidesWhileBusy(t *testing.T) {
	w := New()
	w.Add("w1", "fox")
	if release, after := w.Closed("w1", false); release != "fox" || after != ShowGames {
		t.Fatalf("idle: %q %v", release, after)
	}
	w.Add("w2", "owl")
	if _, after := w.Closed("w2", true); after != HideAll {
		t.Fatalf("busy: %v", after)
	}
}

func TestClosingTheGamesWindowQuitsOnlyWithNoGameOpen(t *testing.T) {
	w := New()
	w.Add("games", Games)
	w.Add("w1", "fox")
	if _, after := w.Closed("games", false); after != Nothing {
		t.Fatalf("with a game open: %v", after)
	}
	w.Closed("w1", false)
	w.Add("games", Games)
	if _, after := w.Closed("games", true); after != HideAll {
		t.Fatalf("busy: %v", after)
	}
	w.Add("games", Games)
	if release, after := w.Closed("games", false); release != "" || after != Quit {
		t.Fatalf("idle: %q %v", release, after)
	}
	if _, after := w.Closed("games", false); after != Nothing {
		t.Fatalf("closed twice: %v", after)
	}
}

func TestShownNamesEachGameOnceAndNotTheGamesWindow(t *testing.T) {
	w := New()
	w.Add("games", Games)
	w.Add("w2", "owl")
	w.Add("w1", "fox")
	w.Add("w3", "fox")
	if got := w.Shown(); !reflect.DeepEqual(got, []string{"fox", "owl"}) {
		t.Fatalf("got %v", got)
	}
}

func TestAddressNamesTheGame(t *testing.T) {
	base := "http://127.0.0.1:8765/"
	for game, want := range map[string]string{
		Games:     base,
		"fox":     base + "games/fox/",
		"cli":     base + "games/cli/",
		"a b?c#d": base + "games/a%20b%3Fc%23d/",
	} {
		if got := Address(base, game); got != want {
			t.Errorf("%q: got %q, want %q", game, got, want)
		}
	}
}

func TestOnlyAPlainIdNamesAGame(t *testing.T) {
	for id, want := range map[string]bool{
		"fox": true, "3f2a-77": true, "cli": true,
		"": false, "a/b": false, `a\b`: false, "a\nb": false, string(make([]byte, 201)): false,
	} {
		if got := Valid(id); got != want {
			t.Errorf("%q: got %v", id, got)
		}
	}
}

func TestTheShownGamesAreKeptForTheRelay(t *testing.T) {
	home := t.TempDir()
	if got := Kept(home); got != nil {
		t.Fatalf("none kept: %v", got)
	}
	if err := Keep(home, []string{"fox", "owl"}); err != nil {
		t.Fatal(err)
	}
	if got := Kept(home); !reflect.DeepEqual(got, []string{"fox", "owl"}) {
		t.Fatalf("got %v", got)
	}
	if err := Keep(home, nil); err != nil {
		t.Fatal(err)
	}
	if got := Kept(home); got == nil || len(got) != 0 {
		t.Fatalf("emptied: %v", got)
	}
}

func TestAPageThatMovedByItselfIsFoundByItsNewGame(t *testing.T) {
	w := New()
	w.Add("main", Games)
	if before, changed := w.Moved("main", "fox"); before != Games || !changed {
		t.Fatalf("got %q %v", before, changed)
	}
	if got, ok := w.Of("fox"); !ok || got != "main" {
		t.Fatalf("fox: %q %v", got, ok)
	}
	if _, ok := w.Of(Games); ok {
		t.Fatal("it is still the games window")
	}
	if before, changed := w.Moved("main", "owl"); before != "fox" || !changed {
		t.Fatalf("got %q %v", before, changed)
	}
	if _, changed := w.Moved("main", "owl"); changed {
		t.Fatal("said twice")
	}
	if _, changed := w.Moved("gone", "owl"); changed {
		t.Fatal("a window that is not recorded moved")
	}
}

func TestOnlyTheWindowOfTheServerInTheLockNamesItsGames(t *testing.T) {
	const ours = "http://127.0.0.1:8123/"
	for lock, want := range map[string][]string{
		"8123\n":     {"owl"}, // this window's own server: what a killed one left is replaced
		"":           {"owl"}, // no lock: nothing else serves
		"not a port": {"owl"},
		"9000":       {"fox"}, // the installed app's, beside a development window
	} {
		home := t.TempDir()
		if err := Keep(home, []string{"fox"}); err != nil {
			t.Fatal(err)
		}
		if lock != "" {
			if err := os.WriteFile(filepath.Join(home, lockFile), []byte(lock), 0o644); err != nil {
				t.Fatal(err)
			}
		}
		if err := KeepFor(home, ours, []string{"owl"}); err != nil {
			t.Fatal(err)
		}
		if got := Kept(home); !reflect.DeepEqual(got, want) {
			t.Errorf("lock %q: %v, want %v", lock, got, want)
		}
	}
}
