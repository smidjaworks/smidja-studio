package find

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// atHome is a workbench home whose windows.json is body ("" for none), and nothing named by the
// environment.
func atHome(t *testing.T, body string) string {
	t.Helper()
	home := t.TempDir()
	t.Setenv("ASSET_WORKBENCH_HOME", home)
	t.Setenv("WORKBENCH_GAME", "")
	t.Setenv("WORKBENCH_URL", "")
	if body != "" {
		windows(t, home, body)
	}
	return home
}

func windows(t *testing.T, home, body string) {
	t.Helper()
	if err := os.WriteFile(filepath.Join(home, WindowsFile), []byte(body), 0o644); err != nil {
		t.Fatal(err)
	}
}

// desktop is the desktop app running on that home: it lists fox, two games called Owl and one whose
// folder has gone, and its lock is kept.
func desktop(t *testing.T, home string) (base string) {
	t.Helper()
	app := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/projects.json" {
			w.Write([]byte(`{}`))
			return
		}
		w.Write([]byte(`{"entries":[{"id":"fox","label":"Fox girl"},{"id":"owl","label":"Owl"},
			{"id":"owl2","label":"Owl"},{"id":"hare","label":"Hare","missing":true}]}`))
	}))
	t.Cleanup(app.Close)
	port := strings.TrimPrefix(app.URL, "http://127.0.0.1:")
	if err := os.WriteFile(filepath.Join(home, LockFile), []byte(port), 0o644); err != nil {
		t.Fatal(err)
	}
	return app.URL + "/"
}

// goesTo fails the test unless the session's next call goes to game.
func goesTo(t *testing.T, s *Session, base, game string) {
	t.Helper()
	if got, err := s.At(context.Background()); err != nil || got != base+"games/"+game+"/" {
		t.Fatalf("not to %s: %q, %v", game, got, err)
	}
}

func TestTheGameGivenWins(t *testing.T) {
	home := atHome(t, `{"games":["fox","owl"]}`)
	base := desktop(t, home)
	goesTo(t, NewSession("", "hare", ByFlag), base, "hare")
	t.Setenv("WORKBENCH_GAME", "owl")
	goesTo(t, NewSession("", "", ByFlag), base, "owl")
}

func TestNoGameInAWindowIsRefused(t *testing.T) {
	for _, body := range []string{`{"games":[]}`, ""} {
		desktop(t, atHome(t, body))
		_, err := NewSession("", "", ByTool).At(context.Background())
		if !errors.Is(err, ErrNoGame) || !strings.Contains(err.Error(), "choose_game") {
			t.Fatalf("windows.json %q: %v", body, err)
		}
	}
}

func TestSeveralGamesInWindowsAreRefusedByNameSayingHowToNameOne(t *testing.T) {
	desktop(t, atHome(t, `{"games":["fox","owl"]}`))
	for how, word := range map[string]string{ByFlag: "--game", ByTool: "choose_game"} {
		_, err := NewSession("", "", how).At(context.Background())
		if err == nil || !strings.Contains(err.Error(), "fox (Fox girl), owl (Owl)") || !strings.Contains(err.Error(), word) {
			t.Fatalf("%v", err)
		}
	}
}

func TestAnAddressAloneNamesNoGame(t *testing.T) {
	base := desktop(t, atHome(t, `{"games":["fox"]}`))
	s := NewSession(base, "", ByTool)
	if _, err := s.At(context.Background()); !errors.Is(err, ErrUnnamed) {
		t.Fatalf("%v", err)
	}
	// The windows are the desktop app's, which may not be the workbench at that address.
	games, err := s.List(context.Background())
	if err != nil || games.WouldTake != "" || games.Games[0].InWindow != nil {
		t.Fatalf("%+v, %v", games, err)
	}
	if _, err := s.Choose(context.Background(), "fox"); err != nil {
		t.Fatal(err)
	}
	goesTo(t, s, base, "fox")
}

func TestASessionKeepsTheGameOfItsFirstCall(t *testing.T) {
	home := atHome(t, `{"games":["fox"]}`)
	base := desktop(t, home)
	s := NewSession("", "", ByTool)
	// The list says what the call would take, and settles nothing.
	if games, err := s.List(context.Background()); err != nil || games.WorksOn != "" || games.WouldTake != "fox" {
		t.Fatalf("%+v, %v", games, err)
	}
	goesTo(t, s, base, "fox")
	windows(t, home, `{"games":["owl"]}`)
	goesTo(t, s, base, "fox")
	games, err := s.List(context.Background())
	if err != nil || games.WorksOn != "fox" || games.WouldTake != "" || *games.Games[0].InWindow || !*games.Games[1].InWindow {
		t.Fatalf("%+v, %v", games, err)
	}
}

func TestAGameIsChosenByItsIdOrItsName(t *testing.T) {
	base := desktop(t, atHome(t, `{"games":["fox","owl"]}`))
	s := NewSession("", "", ByTool)
	for said, id := range map[string]string{"owl2": "owl2", " fox  GIRL ": "fox"} {
		if game, err := s.Choose(context.Background(), said); err != nil || game.ID != id {
			t.Fatalf("%q: %+v, %v", said, game, err)
		}
		goesTo(t, s, base, id)
	}
	// What cannot be chosen is said, and the session stays where it is.
	if _, err := s.Choose(context.Background(), "fox"); err != nil {
		t.Fatal(err)
	}
	for said, want := range map[string]string{
		"Owl":  "several games are called Owl; choose one by its id: owl (Owl), owl2 (Owl)",
		"bear": `there is no game "bear"; there is fox (Fox girl), owl (Owl)`,
		"hare": "the folder of hare (Hare) is not where it was",
	} {
		if _, err := s.Choose(context.Background(), said); err == nil || !strings.HasPrefix(err.Error(), want) {
			t.Errorf("%s: %v", said, err)
		}
	}
	goesTo(t, s, base, "fox")
}

func TestASessionStartedForOneGameTakesNoOther(t *testing.T) {
	base := desktop(t, atHome(t, `{"games":["owl"]}`))
	s := NewSession("", "fox", ByTool)
	if _, err := s.Choose(context.Background(), "owl"); err == nil || !strings.Contains(err.Error(), "for the game fox alone (--game)") {
		t.Fatalf("%v", err)
	}
	if _, err := s.Choose(context.Background(), "Fox girl"); err != nil {
		t.Fatalf("the game it has: %v", err)
	}
	goesTo(t, s, base, "fox")
	if games, err := s.List(context.Background()); err != nil || games.WorksOn != "fox" || games.FixedBy != "--game" {
		t.Fatalf("%+v, %v", games, err)
	}
}

func TestAnAddressOfAGamesPageNamesTheGame(t *testing.T) {
	const page = "http://127.0.0.1:1/games/fox/#/assets"
	for name, c := range map[string]struct{ url, game, keptURL, keptGame, want string }{
		"the address":                    {url: page, want: "fox"},
		"--game comes first":             {url: page, game: "owl", want: "owl"},
		"the address, not the kept game": {url: page, keptGame: "owl", want: "fox"},
		"the kept address":               {keptURL: page, want: "fox"},
		"the kept game comes first":      {keptURL: page, keptGame: "owl", want: "owl"},
	} {
		t.Setenv("WORKBENCH_URL", c.keptURL)
		t.Setenv("WORKBENCH_GAME", c.keptGame)
		got, err := NewSession(c.url, c.game, ByFlag).At(context.Background())
		if err != nil || got != "http://127.0.0.1:1/games/"+c.want+"/" {
			t.Errorf("%s: %q, %v", name, got, err)
		}
	}
}

func TestScopedPutsTheGamesPrefix(t *testing.T) {
	base := "http://127.0.0.1:31288/"
	for game, want := range map[string]string{"": base, "fox": base + "games/fox/", "a b": base + "games/a%20b/"} {
		if got := Scoped(base, game); got != want {
			t.Errorf("%q: got %q, want %q", game, got, want)
		}
	}
}
