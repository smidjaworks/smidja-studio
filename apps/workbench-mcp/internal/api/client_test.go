package api

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func at(server *httptest.Server) func(context.Context) (string, error) {
	return func(context.Context) (string, error) { return server.URL + "/", nil }
}

func TestARefusalIsTheWorkbenchsMessageAndCode(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusNotFound)
		w.Write([]byte(`{"code": "board.missing", "message": "there is no board 9", "params": {}, "errors": []}`))
	}))
	defer server.Close()
	_, err := New("test", at(server), at(server)).Call(context.Background(), "read_board", json.RawMessage(`{"board": "9"}`))
	var refused *Refusal
	if !errors.As(err, &refused) || refused.Code != "board.missing" || err.Error() != "there is no board 9 (board.missing)" {
		t.Fatalf("%#v", err)
	}
}

func TestARefusalSaysEveryProblemBehindIt(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusBadRequest)
		w.Write([]byte(`{"code": "agent.bad_args", "message": "add_swatch: too many colours", "params": {}, "errors": [
			{"code": "agent.bad_args", "message": "too many colours", "field": "colours", "params": {}},
			{"code": "agent.bad_args", "message": "not a colour", "field": "colours.2", "params": {}}]}`))
	}))
	defer server.Close()
	_, err := New("test", at(server), at(server)).Call(context.Background(), "add_swatch", json.RawMessage(`{}`))
	want := "add_swatch: too many colours (agent.bad_args); colours: too many colours; colours.2: not a colour"
	if err == nil || err.Error() != want {
		t.Fatalf("%v", err)
	}
}

func TestAProblemTheMessageSaysIsNotSaidAgain(t *testing.T) {
	refused := Refusal{Code: "agent.bad_args", Message: "list_renders: limit: 500 is too many; state: no", Errors: []Problem{
		{Field: "limit", Message: "limit: 500 is too many"},
		{Field: "state", Message: "no"},
		{Field: "offset", Message: "offset: -1 is too few"},
	}}
	want := "list_renders: limit: 500 is too many; state: no (agent.bad_args); offset: -1 is too few"
	if refused.Error() != want {
		t.Fatalf("%s", refused.Error())
	}
}

func TestACallIsForwardedAsItCameWithThisWritersName(t *testing.T) {
	var clients []string
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost || r.URL.Path != "/agent/tools/add_note" {
			t.Errorf("%s %s", r.Method, r.URL.Path)
		}
		body, _ := io.ReadAll(r.Body)
		if string(body) != `{"text": "# Lantern"}` {
			t.Errorf("sent %s", body)
		}
		clients = append(clients, r.Header.Get("X-Agent-Client"))
		w.Write([]byte(`{"result": {"board": "1", "id": "n1", "rev": 4}}`))
	}))
	defer server.Close()
	client := New(Agent(), at(server), at(server))
	for range 2 {
		answer, err := client.Call(context.Background(), "add_note", json.RawMessage(`{"text": "# Lantern"}`))
		if err != nil || !strings.Contains(string(answer.Result), `"n1"`) {
			t.Fatalf("%s, %v", answer.Result, err)
		}
	}
	if len(clients) != 2 || !strings.HasPrefix(clients[0], "mcp-") || clients[1] != clients[0] {
		t.Fatalf("%v", clients)
	}
}

func TestTheToolsAreListedFromTheWorkbench(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"tools": [{"name": "list_boards", "description": "d", "inputSchema": {"type": "object"}, "outputSchema": {"type": "object"}}]}`))
	}))
	defer server.Close()
	tools, err := New("test", at(server), at(server)).Tools(context.Background())
	if err != nil || len(tools) != 1 || tools[0].Name != "list_boards" || string(tools[0].InputSchema) != `{"type": "object"}` {
		t.Fatalf("%+v, %v", tools, err)
	}
}

func TestNoWorkbenchIsSaidPlainly(t *testing.T) {
	gone := errors.New("the workbench is not running")
	nowhere := func(context.Context) (string, error) { return "", gone }
	_, err := New("test", nowhere, nowhere).Tools(context.Background())
	if !errors.Is(err, gone) {
		t.Fatal(err)
	}
}

func TestAToolOnFilesIsCalledAtTheWorkbenchAndNotUnderAGame(t *testing.T) {
	var asked []string
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		asked = append(asked, r.URL.Path)
		w.Write([]byte(`{"result": {}}`))
	}))
	defer server.Close()
	noGame := func(context.Context) (string, error) { return "", errors.New("no game is open") }
	client := New("test", noGame, at(server))
	if _, err := client.Call(context.Background(), "files_pack_sprites", json.RawMessage(`{}`)); err != nil {
		t.Fatal(err)
	}
	if _, err := client.Call(context.Background(), "make_sheet", json.RawMessage(`{}`)); err == nil {
		t.Fatal("a game's tool needs a game")
	}
	if len(asked) != 1 || asked[0] != "/files/files_pack_sprites" {
		t.Fatalf("%v", asked)
	}
}

func TestTheListIsAskedForWithNoGameOpen(t *testing.T) {
	var asked string
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		asked = r.URL.Path
		w.Write([]byte(`{"tools": []}`))
	}))
	defer server.Close()
	noGame := func(context.Context) (string, error) { return "", errors.New("no game is open") }
	if _, err := New("test", noGame, at(server)).Tools(context.Background()); err != nil || asked != "/agent/tools" {
		t.Fatalf("%q, %v", asked, err)
	}
}

func TestAnAnswerThatIsLateIsSaidToBePerhapsStillAtWork(t *testing.T) {
	done := make(chan struct{})
	server := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { <-done }))
	defer server.Close()
	defer close(done)
	client := New(Agent(), at(server), at(server))
	if client.wait < 10*time.Minute {
		t.Fatalf("a call is waited for %s only", client.wait)
	}
	client.wait = 20 * time.Millisecond
	_, err := client.Call(context.Background(), "remove_background", json.RawMessage(`{}`))
	if err == nil || !strings.Contains(err.Error(), "may still be working") {
		t.Fatalf("%v", err)
	}
}

func TestARouteThatNeedsAGameIsAskedOfTheGameThen(t *testing.T) {
	var asked []string
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		asked = append(asked, r.URL.Path)
		if r.URL.Path == "/renders" {
			w.WriteHeader(http.StatusConflict)
			w.Write([]byte(`{"code": "game.unnamed", "message": "name the game", "params": {}, "errors": []}`))
			return
		}
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"ok": true}`))
	}))
	defer server.Close()
	inGame := func(context.Context) (string, error) { return server.URL + "/games/cli/", nil }
	client := New(Terminal, inGame, at(server))
	for _, path := range []string{"projects.json", "renders"} {
		body, kind, err := client.Open(context.Background(), path)
		if err != nil || kind != "application/json" {
			t.Fatalf("%s: %q, %v", path, kind, err)
		}
		if data, _ := io.ReadAll(body); string(data) != `{"ok": true}` {
			t.Fatalf("%s", data)
		}
		body.Close()
	}
	if strings.Join(asked, " ") != "/projects.json /renders /games/cli/renders" {
		t.Fatalf("%v", asked)
	}
	var read struct {
		OK bool `json:"ok"`
	}
	if err := client.Read(context.Background(), "renders", &read); err != nil || !read.OK {
		t.Fatalf("%v", err)
	}
}
