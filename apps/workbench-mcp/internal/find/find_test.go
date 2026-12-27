package find

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestTheAddressGivenWins(t *testing.T) {
	t.Setenv("WORKBENCH_URL", "http://127.0.0.1:1/")
	got, err := Base(context.Background(), "http://127.0.0.1:31288")
	if err != nil || got != "http://127.0.0.1:31288/" {
		t.Fatalf("%q, %v", got, err)
	}
	got, err = Base(context.Background(), "")
	if err != nil || got != "http://127.0.0.1:1/" {
		t.Fatalf("from the environment: %q, %v", got, err)
	}
}

func TestAnAddressIsReadAsAPersonWritesIt(t *testing.T) {
	for given, want := range map[string][2]string{
		"127.0.0.1:31288":                             {"http://127.0.0.1:31288/", ""},
		"localhost:31288/":                            {"http://localhost:31288/", ""},
		"http://127.0.0.1:31288/games/fox/#/assets":   {"http://127.0.0.1:31288/", "fox"},
		"http://127.0.0.1:31288/games/a%20b/":         {"http://127.0.0.1:31288/", "a b"},
		"https://studio.test/under/games/fox?x=1#/ab": {"https://studio.test/under/", "fox"},
	} {
		base, game, err := address(given)
		if err != nil || base != want[0] || game != want[1] {
			t.Errorf("%s: %q, %q, %v", given, base, game, err)
		}
	}
	for _, wrong := range []string{"http://", "ftp://127.0.0.1", "http://127.0.0.1:port", "::"} {
		if _, err := Base(context.Background(), wrong); err == nil || !strings.Contains(err.Error(), "is no address of a workbench") {
			t.Errorf("%s: %v", wrong, err)
		}
	}
}

func TestTheDesktopAppIsFoundByItsLock(t *testing.T) {
	workbench := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/settings.json" {
			w.Write([]byte("{}"))
			return
		}
		http.NotFound(w, r)
	}))
	defer workbench.Close()
	home := t.TempDir()
	t.Setenv("WORKBENCH_URL", "")
	t.Setenv("ASSET_WORKBENCH_HOME", home)
	address, _ := url.Parse(workbench.URL)
	if err := os.WriteFile(filepath.Join(home, LockFile), []byte(address.Port()+"\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	got, err := Base(context.Background(), "")
	if err != nil || got != "http://127.0.0.1:"+address.Port()+"/" {
		t.Fatalf("%q, %v", got, err)
	}
}

func TestALockNobodyAnswersIsNotRunning(t *testing.T) {
	home := t.TempDir()
	t.Setenv("WORKBENCH_URL", "")
	t.Setenv("ASSET_WORKBENCH_HOME", home)
	if _, err := Base(context.Background(), ""); !errors.Is(err, ErrNotRunning) {
		t.Fatalf("no lock: %v", err)
	}
	// A port nothing listens on: the lock outlived the app.
	os.WriteFile(filepath.Join(home, LockFile), []byte("1"), 0o644)
	if _, err := Base(context.Background(), ""); !errors.Is(err, ErrNotRunning) {
		t.Fatalf("stale lock: %v", err)
	}
	os.WriteFile(filepath.Join(home, LockFile), []byte("not a port"), 0o644)
	if _, err := Base(context.Background(), ""); !errors.Is(err, ErrNotRunning) {
		t.Fatalf("bad lock: %v", err)
	}
}

func TestAWorkbenchSlowToAnswerIsBusyNotStopped(t *testing.T) {
	probeWait = 100 * time.Millisecond
	t.Cleanup(func() { probeWait = 5 * time.Second })
	let := make(chan struct{})
	workbench := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { <-let }))
	defer workbench.Close()
	defer close(let) // first, so the server's close does not wait on the request
	home := t.TempDir()
	t.Setenv("WORKBENCH_URL", "")
	t.Setenv("ASSET_WORKBENCH_HOME", home)
	address, _ := url.Parse(workbench.URL)
	if err := os.WriteFile(filepath.Join(home, LockFile), []byte(address.Port()), 0o644); err != nil {
		t.Fatal(err)
	}
	_, err := Base(context.Background(), "")
	if !errors.Is(err, ErrBusy) || errors.Is(err, ErrNotRunning) || !strings.Contains(err.Error(), address.Port()) {
		t.Fatalf("%v", err)
	}
}
