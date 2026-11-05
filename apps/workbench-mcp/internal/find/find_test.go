package find

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"testing"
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
