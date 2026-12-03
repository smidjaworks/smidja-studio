package sidecar

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"
)

func TestTheServerIsTheBundledPythonForTheWindow(t *testing.T) {
	command := Command(Python("C:/Apps/Smidja Studio"), 8765, []string{"D:/games/meadow"})

	if want := filepath.Join("C:/Apps/Smidja Studio", "runtime", "pythonw.exe"); command.Path != want {
		t.Errorf("runs %q, want %q", command.Path, want)
	}
	want := []string{command.Path, "-m", "asset_workbench.desktop", "--shell", "--port", "8765", "D:/games/meadow"}
	if !slices.Equal(command.Args, want) {
		t.Errorf("args %v, want %v", command.Args, want)
	}
	if !slices.Contains(command.Env, LauncherEnv) {
		t.Error("the server is not told a launcher started it")
	}
}

func TestAFreePortIsFree(t *testing.T) {
	port, err := FreePort()
	if err != nil || port <= 0 {
		t.Fatalf("port %d, err %v", port, err)
	}
}

func server(t *testing.T, routes map[string]http.HandlerFunc) string {
	t.Helper()
	mux := http.NewServeMux()
	for route, handler := range routes {
		mux.HandleFunc(route, handler)
	}
	s := httptest.NewServer(mux)
	t.Cleanup(s.Close)
	return s.URL + "/"
}

func TestReadyOnceHealthAnswers(t *testing.T) {
	asked := 0
	address := server(t, map[string]http.HandlerFunc{"GET /health": func(w http.ResponseWriter, _ *http.Request) {
		if asked++; asked < 3 {
			w.WriteHeader(http.StatusServiceUnavailable)
			return
		}
		w.Write([]byte(`{"ok": true}`))
	}})
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	if err := WaitReady(ctx, address, make(chan struct{})); err != nil {
		t.Fatal(err)
	}
}

func TestNotReadyWhenTheServerExitsFirst(t *testing.T) {
	exited := make(chan struct{})
	close(exited)

	err := WaitReady(context.Background(), "http://127.0.0.1:1/", exited)

	if !errors.Is(err, ErrExited) {
		t.Fatalf("got %v", err)
	}
}

func TestBusySaysWhatRunsOrNothing(t *testing.T) {
	for body, want := range map[string]string{
		`{"busy": "a render is running"}`: "a render is running",
		`{"busy": null}`:                  "",
		`garbled`:                         "",
	} {
		address := server(t, map[string]http.HandlerFunc{"GET /busy": func(w http.ResponseWriter, _ *http.Request) {
			w.Write([]byte(body))
		}})
		if got := Busy(address); got != want {
			t.Errorf("%s: got %q, want %q", body, got, want)
		}
	}
	if got := Busy("http://127.0.0.1:1/"); got != "" {
		t.Errorf("no server: got %q", got)
	}
}

func TestQuitPostsQuit(t *testing.T) {
	quit := make(chan struct{}, 1)
	address := server(t, map[string]http.HandlerFunc{"POST /quit": func(w http.ResponseWriter, _ *http.Request) {
		quit <- struct{}{}
		w.Write([]byte(`{"ok": true}`))
	}})

	Quit(address)

	select {
	case <-quit:
	default:
		t.Fatal("POST /quit was not sent")
	}
}

func TestTheLogIsAddedToUntilItIsTooBig(t *testing.T) {
	home := t.TempDir()
	write := func(text string) {
		log, err := OpenLog(home)
		if err != nil {
			t.Fatal(err)
		}
		log.WriteString(text)
		log.Close()
	}
	path := filepath.Join(home, "logs", "desktop.log")

	write("first\n")
	write("second\n")
	if got, _ := os.ReadFile(path); string(got) != "first\nsecond\n" {
		t.Fatalf("got %q", got)
	}

	write(strings.Repeat("x", LogLimit+1))
	write("afresh\n")
	if got, _ := os.ReadFile(path); string(got) != "afresh\n" {
		t.Fatalf("got %d bytes, want it started afresh", len(got))
	}
}
