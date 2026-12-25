package sidecar

import (
	"context"
	"encoding/json"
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
	python := filepath.Join("C:/Apps/Smidja Studio", "runtime", "pythonw.exe")

	command := Command(python, 8765, []string{"D:/games/meadow"})

	if command.Path != python {
		t.Errorf("runs %q, want %q", command.Path, python)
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

func TestTheServerAnswersOnlyWhenHealthSaysOK(t *testing.T) {
	up := server(t, map[string]http.HandlerFunc{"GET /health": func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"ok": true}`))
	}})
	down := server(t, map[string]http.HandlerFunc{"GET /health": func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusServiceUnavailable)
	}})
	if !Answers(up) || Answers(down) || Answers("http://127.0.0.1:1/") {
		t.Fatal("Answers should be true only for a 200 from /health")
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
	if kept, _ := os.Stat(path + ".1"); kept == nil || kept.Size() != int64(len("first\nsecond\n")+LogLimit+1) {
		t.Fatal("the log it replaced is not kept as desktop.log.1")
	}
}

func TestTheRenderLineIsRead(t *testing.T) {
	address := server(t, map[string]http.HandlerFunc{"GET /renders": func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"paused": false, "reason": null, "running": "r1",
			"entries": [{"id": "r1", "label": "fox girl run", "state": "running", "body": {}}],
			"progress": {"done": 3, "total": 12, "held": [], "waiting_for_comfy": false}}`))
	}})
	line := RenderLine(address)
	if line == nil || len(line.Entries) != 1 || line.Entries[0].Label != "fox girl run" || line.Progress.Done != 3 || *line.Progress.Total != 12 {
		t.Fatalf("got %+v", line)
	}
}

func TestNoGameOpenIsNoLine(t *testing.T) {
	address := server(t, map[string]http.HandlerFunc{"GET /renders": func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusConflict)
		w.Write([]byte(`{"code": "project.none_open"}`))
	}})
	if line := RenderLine(address); line != nil {
		t.Errorf("got %+v", line)
	}
	if line := RenderLine("http://127.0.0.1:1/"); line != nil {
		t.Errorf("no server: got %+v", line)
	}
}

func TestTheLineIsPausedAndResumed(t *testing.T) {
	asked := make(chan string, 2)
	answer := func(w http.ResponseWriter, r *http.Request) {
		asked <- r.URL.Path
		w.Write([]byte(`{}`))
	}
	address := server(t, map[string]http.HandlerFunc{"POST /renders/pause": answer, "POST /renders/resume": answer})

	HoldLine(address, true)
	HoldLine(address, false)

	if first, second := <-asked, <-asked; first != "/renders/pause" || second != "/renders/resume" {
		t.Errorf("asked %s, then %s", first, second)
	}
}

func TestCloseGamePostsTheGamesId(t *testing.T) {
	said := make(chan string, 1)
	address := server(t, map[string]http.HandlerFunc{"POST /projects/close": func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			ID string `json:"id"`
		}
		_ = json.NewDecoder(r.Body).Decode(&body)
		said <- body.ID
		w.Write([]byte(`{}`))
	}})

	CloseGame(address, "fox")

	select {
	case id := <-said:
		if id != "fox" {
			t.Fatalf("closed %q", id)
		}
	default:
		t.Fatal("POST /projects/close was not sent")
	}
}

func TestTheRenderLineIsAskedUnderTheGamesPrefix(t *testing.T) {
	address := server(t, map[string]http.HandlerFunc{"GET /games/fox/renders": func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"paused": true, "queue": []}`))
	}})
	if RenderLine(address+"games/fox/") == nil {
		t.Fatal("the game's render line was not read")
	}
}

func TestAGameIsFoundByItsFolder(t *testing.T) {
	address := server(t, map[string]http.HandlerFunc{"GET /projects/godot/link": func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Query().Get("folder") == "D:/games/fox & hare+" {
			w.Write([]byte(`{"game": "fox", "label": "Fox", "app_version": "1.0.0", "contract": 1}`))
			return
		}
		w.Write([]byte(`{"game": null, "label": null, "app_version": "1.0.0", "contract": 1}`))
	}})
	if game, err := GameAt(address, "D:/games/fox & hare+"); err != nil || game != "fox" {
		t.Errorf("listed: %q, %v", game, err)
	}
	if game, err := GameAt(address, "D:/games/owl"); err != nil || game != "" {
		t.Errorf("not listed: %q, %v", game, err)
	}
}

func TestAServerThatCannotSayWhichGameIsAnError(t *testing.T) {
	address := server(t, nil) // 404: an older server
	if _, err := GameAt(address, "D:/games/fox"); err == nil {
		t.Error("no error finding")
	}
	if _, err := AddGame(address, "D:/games/fox"); err == nil {
		t.Error("no error adding")
	}
}

func TestAGameIsAddedByItsFolderAlone(t *testing.T) {
	var sent map[string]any
	address := server(t, map[string]http.HandlerFunc{"POST /projects/add": func(w http.ResponseWriter, r *http.Request) {
		_ = json.NewDecoder(r.Body).Decode(&sent)
		w.Write([]byte(`{"id": "fox", "label": "fox"}`))
	}})
	if game, err := AddGame(address, "D:/games/fox"); err != nil || game != "fox" {
		t.Fatalf("%q, %v", game, err)
	}
	if len(sent) != 1 || sent["path"] != "D:/games/fox" { // no gitignore: the person was not asked
		t.Fatalf("sent %v", sent)
	}
}

func TestQuittingLosesWhatRunsAndWhatIsNotSaid(t *testing.T) {
	busyWait = 500 * time.Millisecond
	t.Cleanup(func() { busyWait = 3 * time.Second })
	let := make(chan struct{})
	for name, each := range map[string]struct {
		answer http.HandlerFunc
		want   string
	}{
		"runs":    {func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte(`{"busy": "a job is running"}`)) }, "a job is running"},
		"nothing": {func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte(`{"busy": null}`)) }, ""},
		"error":   {func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(http.StatusInternalServerError) }, Unknown},
		"silent":  {func(http.ResponseWriter, *http.Request) { <-let }, Unknown},
	} {
		if got := Lost(server(t, map[string]http.HandlerFunc{"GET /busy": each.answer})); got != each.want {
			t.Errorf("%s: got %q, want %q", name, got, each.want)
		}
	}
	close(let) // before the servers close, which wait for their requests
	if got := Lost("http://127.0.0.1:1/"); got != "" {
		t.Errorf("a server that is gone: got %q", got)
	}
}
