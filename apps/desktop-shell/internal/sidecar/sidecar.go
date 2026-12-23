// Package sidecar runs the workbench's server for the window: the bundled Python on
// `asset_workbench.desktop --shell --port N`, inside a job that ends it with the window, and the
// few calls the window makes to it (is it up, what still runs, the render line, stop).
package sidecar

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/traystate"
)

// LauncherEnv tells the server an installed copy's launcher started it, so the update's
// install is offered (services/updates.py, LAUNCHER_ENV).
const LauncherEnv = "SMIDJA_LAUNCHER=1"

// Command is the server for the window on port, run by python (desktop.Python), with extra (a
// workspace folder to open) after.
func Command(python string, port int, extra []string) *exec.Cmd {
	args := append([]string{"-m", "asset_workbench.desktop", "--shell", "--port", fmt.Sprint(port)}, extra...)
	command := exec.Command(python, args...)
	command.Env = append(os.Environ(), LauncherEnv)
	return command
}

// FreePort is a port nothing listens on just now.
func FreePort() (int, error) {
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return 0, err
	}
	defer listener.Close()
	return listener.Addr().(*net.TCPAddr).Port, nil
}

// LogLimit is the size past which the server's log is started afresh at the next start; the one
// it replaces is kept as desktop.log.1, so a failure's log outlives one more start.
const LogLimit = 1_000_000

// OpenLog is <home>\logs\desktop.log, opened for the server's output: a child is never without
// stdout and stderr (they are the null device when not given), so the server cannot find its log
// by itself having none.
func OpenLog(home string) (*os.File, error) {
	path := LogPath(home)
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, err
	}
	if info, err := os.Stat(path); err == nil && info.Size() > LogLimit {
		_ = os.Rename(path, path+".1") // on Windows it replaces the older one
	}
	return os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
}

// LogPath is <home>\logs\desktop.log, where the server's output goes.
func LogPath(home string) string { return filepath.Join(home, "logs", "desktop.log") }

// Address is the server's page on port.
func Address(port int) string { return fmt.Sprintf("http://127.0.0.1:%d/", port) }

// ErrExited says the server stopped before it answered.
var ErrExited = errors.New("the server stopped before it answered")

// WaitReady asks address's /health until it answers, the server exits (exited closes) or ctx ends.
func WaitReady(ctx context.Context, address string, exited <-chan struct{}) error {
	client := http.Client{Timeout: time.Second}
	tick := time.NewTicker(200 * time.Millisecond)
	defer tick.Stop()
	for {
		if answer, err := client.Get(address + "health"); err == nil {
			answer.Body.Close()
			if answer.StatusCode == http.StatusOK {
				return nil
			}
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-exited:
			return ErrExited
		case <-tick.C:
		}
	}
}

// Answers says whether the server answers `GET /health` within a few seconds: alive and not hung.
func Answers(address string) bool {
	client := http.Client{Timeout: 3 * time.Second}
	answer, err := client.Get(address + "health")
	if err != nil {
		return false
	}
	answer.Body.Close()
	return answer.StatusCode == http.StatusOK
}

// Busy is what still runs in the server, in a few words, or "" when nothing does (or it cannot
// say: a server that does not answer has nothing left to lose).
func Busy(address string) string {
	client := http.Client{Timeout: 3 * time.Second}
	answer, err := client.Get(address + "busy")
	if err != nil {
		return ""
	}
	defer answer.Body.Close()
	var said struct {
		Busy *string `json:"busy"`
	}
	if answer.StatusCode != http.StatusOK || json.NewDecoder(answer.Body).Decode(&said) != nil || said.Busy == nil {
		return ""
	}
	return *said.Busy
}

// RenderLine is the open game's render line (`GET /renders`), or nil when no game is open or the
// server does not answer.
func RenderLine(address string) *traystate.Line {
	client := http.Client{Timeout: 3 * time.Second}
	answer, err := client.Get(address + "renders")
	if err != nil {
		return nil
	}
	defer answer.Body.Close()
	var line traystate.Line
	if answer.StatusCode != http.StatusOK || json.NewDecoder(answer.Body).Decode(&line) != nil {
		return nil
	}
	return &line
}

// HoldLine pauses the open game's render line (`POST /renders/pause`) when hold, else resumes it
// (`POST /renders/resume`), as the page's render controls do.
func HoldLine(address string, hold bool) {
	route := "renders/resume"
	if hold {
		route = "renders/pause"
	}
	client := http.Client{Timeout: 3 * time.Second}
	if answer, err := client.Post(address+route, "application/json", nil); err == nil {
		answer.Body.Close()
	}
}

// GameAt is the id of the listed game that lives in folder, a Godot project's
// (`GET /projects/godot/link`), or "" when none does.
func GameAt(address, folder string) (string, error) {
	client := http.Client{Timeout: 10 * time.Second}
	answer, err := client.Get(address + "projects/godot/link?folder=" + url.QueryEscape(folder))
	if err != nil {
		return "", err
	}
	defer answer.Body.Close()
	var said struct {
		Game *string `json:"game"`
	}
	if err := read(answer, &said); err != nil || said.Game == nil {
		return "", err
	}
	return *said.Game, nil
}

// AddGame lists the game in folder (`POST /projects/add`), as the open dialog does with its
// .gitignore tick off, and answers its id.
func AddGame(address, folder string) (string, error) {
	body, err := json.Marshal(map[string]string{"path": folder})
	if err != nil {
		return "", err
	}
	client := http.Client{Timeout: 10 * time.Second}
	answer, err := client.Post(address+"projects/add", "application/json", bytes.NewReader(body))
	if err != nil {
		return "", err
	}
	defer answer.Body.Close()
	var said struct {
		ID string `json:"id"`
	}
	err = read(answer, &said)
	return said.ID, err
}

// read decodes answer's JSON into said; any status but 200 is an error.
func read(answer *http.Response, said any) error {
	if answer.StatusCode != http.StatusOK {
		return fmt.Errorf("the server answered %s", answer.Status)
	}
	return json.NewDecoder(answer.Body).Decode(said)
}

// Quit asks the server to stop; it does once its answer is out.
func Quit(address string) {
	client := http.Client{Timeout: 3 * time.Second}
	if answer, err := client.Post(address+"quit", "application/json", nil); err == nil {
		answer.Body.Close()
	}
}

// CloseGame tells the server a game's last window closed (`POST /projects/close`, ADR 0009): it may
// let the game go, which it does not while the game's renders or recipes run.
func CloseGame(address, game string) {
	body, err := json.Marshal(map[string]string{"id": game})
	if err != nil {
		return
	}
	client := http.Client{Timeout: 3 * time.Second}
	if answer, err := client.Post(address+"projects/close", "application/json", bytes.NewReader(body)); err == nil {
		answer.Body.Close()
	}
}
