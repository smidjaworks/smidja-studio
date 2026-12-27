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

func keptWindows(t *testing.T, body string) string {
	t.Helper()
	home := t.TempDir()
	t.Setenv("ASSET_WORKBENCH_HOME", home)
	t.Setenv("WORKBENCH_GAME", "")
	if body != "" {
		if err := os.WriteFile(filepath.Join(home, WindowsFile), []byte(body), 0o644); err != nil {
			t.Fatal(err)
		}
	}
	return home
}

func TestTheGameGivenWins(t *testing.T) {
	keptWindows(t, `{"games":["fox","owl"]}`)
	if got, err := Game(context.Background(), "", "hare", true); err != nil || got != "hare" {
		t.Fatalf("%q, %v", got, err)
	}
	t.Setenv("WORKBENCH_GAME", "owl")
	if got, err := Game(context.Background(), "", "", true); err != nil || got != "owl" {
		t.Fatalf("from the environment: %q, %v", got, err)
	}
}

func TestTheOneGameInAWindowIsTaken(t *testing.T) {
	keptWindows(t, `{"games":["fox"]}`)
	if got, err := Game(context.Background(), "", "", true); err != nil || got != "fox" {
		t.Fatalf("%q, %v", got, err)
	}
}

func TestNoGameInAWindowIsRefused(t *testing.T) {
	keptWindows(t, `{"games":[]}`)
	if _, err := Game(context.Background(), "", "", true); !errors.Is(err, ErrNoGame) {
		t.Fatalf("%v", err)
	}
}

func TestSeveralGamesInWindowsAreRefusedByName(t *testing.T) {
	workbench := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"entries":[{"id":"fox","label":"Fox girl"},{"id":"owl","label":"Owl"}]}`))
	}))
	defer workbench.Close()
	keptWindows(t, `{"games":["fox","owl"]}`)
	_, err := Game(context.Background(), workbench.URL+"/", "", true)
	if err == nil || !strings.Contains(err.Error(), "fox (Fox girl), owl (Owl)") || !strings.Contains(err.Error(), "--game") {
		t.Fatalf("%v", err)
	}
}

func TestWithoutAGameNamedNoneIsGuessed(t *testing.T) {
	keptWindows(t, "")
	if _, err := Game(context.Background(), "", "", true); !errors.Is(err, ErrNoGame) {
		t.Fatalf("no windows.json: %v", err)
	}
	keptWindows(t, `{"games":["fox","owl"]}`)
	if _, err := Game(context.Background(), "", "", false); !errors.Is(err, ErrUnnamed) {
		t.Fatalf("an address given: %v", err)
	}
}

func TestACommandKeepsTheGameItBeganWith(t *testing.T) {
	workbench := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write([]byte(`{}`)) }))
	defer workbench.Close()
	home := keptWindows(t, `{"games":["fox"]}`)
	lock := strings.TrimPrefix(workbench.URL, "http://127.0.0.1:")
	if err := os.WriteFile(filepath.Join(home, LockFile), []byte(lock), 0o644); err != nil {
		t.Fatal(err)
	}
	t.Setenv("WORKBENCH_URL", "")
	at := Settled("", "")
	want := workbench.URL + "/games/fox/"
	if got, err := at(context.Background()); err != nil || got != want {
		t.Fatalf("%q, %v", got, err)
	}
	os.WriteFile(filepath.Join(home, WindowsFile), []byte(`{"games":["owl"]}`), 0o644)
	if got, err := at(context.Background()); err != nil || got != want {
		t.Fatalf("with another game in the window: %q, %v", got, err)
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
		got, err := Scope(context.Background(), c.url, c.game)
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
