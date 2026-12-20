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

func TestWithoutTheAppsWindowsNoGameIsNamed(t *testing.T) {
	keptWindows(t, "")
	if got, err := Game(context.Background(), "", "", true); err != nil || got != "" {
		t.Fatalf("no windows.json: %q, %v", got, err)
	}
	keptWindows(t, `{"games":["fox","owl"]}`)
	if got, err := Game(context.Background(), "", "", false); err != nil || got != "" {
		t.Fatalf("an address given: %q, %v", got, err)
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
