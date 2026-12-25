// Package windows keeps which of the shell's windows shows which game (ADR 0009): one window per
// game, and the games window, which shows none. It is plain bookkeeping, no Wails: the shell asks
// it where a game's window is, records a window that loads another game, and asks what follows a
// close. It also writes the games shown in a window to the home's windows.json, where
// workbench-mcp reads which game it relays to when it is not told one.
package windows

import (
	"encoding/json"
	"net/url"
	"os"
	"path/filepath"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"
)

// Games is the game of the games window: none.
const Games = ""

// File is where the games shown in a window are kept in the home, for workbench-mcp.
const File = "windows.json"

// Windows is which window (by its name) shows which game, and the order they were last in front.
type Windows struct {
	mu    sync.Mutex
	shows map[string]string // window -> game; Games for the games window
	front []string          // windows, the last in front last
}

// New is no windows.
func New() *Windows { return &Windows{shows: map[string]string{}} }

// Add records window as showing game, and in front.
func (w *Windows) Add(window, game string) {
	w.mu.Lock()
	defer w.mu.Unlock()
	w.shows[window] = game
	w.toFront(window)
}

// Of is the window that shows game, the one last in front when two do, and whether one does.
func (w *Windows) Of(game string) (string, bool) {
	w.mu.Lock()
	defer w.mu.Unlock()
	for i := len(w.front) - 1; i >= 0; i-- {
		if shown, ok := w.shows[w.front[i]]; ok && shown == game {
			return w.front[i], true
		}
	}
	return "", false
}

// Game is the game window shows, and whether the window is recorded at all.
func (w *Windows) Game(window string) (string, bool) {
	w.mu.Lock()
	defer w.mu.Unlock()
	game, ok := w.shows[window]
	return game, ok
}

// Front records window as the one in front now (it was focused).
func (w *Windows) Front(window string) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if _, ok := w.shows[window]; ok {
		w.toFront(window)
	}
}

func (w *Windows) toFront(window string) {
	w.front = slices.DeleteFunc(w.front, func(name string) bool { return name == window })
	w.front = append(w.front, window)
}

// Last is the window last in front, and whether there is any.
func (w *Windows) Last() (string, bool) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if len(w.front) == 0 {
		return "", false
	}
	return w.front[len(w.front)-1], true
}

// Shown is every game shown in a window, sorted; the games window's is not one.
func (w *Windows) Shown() []string {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.shown()
}

func (w *Windows) shown() []string {
	games := []string{}
	for _, game := range w.shows {
		if game != Games && !slices.Contains(games, game) {
			games = append(games, game)
		}
	}
	sort.Strings(games)
	return games
}

// Here is `game:here:<id>` from window: the window to show, and whether window loads game. A game
// shown in another window shows that window and window keeps its own; a game window already shows
// asks nothing; otherwise window's record moves to game and it loads it.
func (w *Windows) Here(window, game string) (show string, load bool) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if _, ok := w.shows[window]; !ok {
		return "", false
	}
	if w.shows[window] == game {
		return window, false
	}
	for name, shown := range w.shows {
		if shown == game && name != window && game != Games {
			return name, false
		}
	}
	w.shows[window] = game
	w.toFront(window)
	return window, true
}

// Moved records that window's page went to game by itself (Games for the games page), and answers
// the game it showed and whether that changed anything: not for a window that is not recorded.
func (w *Windows) Moved(window, game string) (before string, changed bool) {
	w.mu.Lock()
	defer w.mu.Unlock()
	before, ok := w.shows[window]
	if !ok || before == game {
		return "", false
	}
	w.shows[window] = game
	return before, true
}

// After is what follows a window's close.
type After int

const (
	// Nothing: other game windows are still open.
	Nothing After = iota
	// ShowGames: the last game window closed with nothing running; the games window shows.
	ShowGames
	// HideAll: the last window closed while a render or recipe runs; everything goes to the tray.
	HideAll
	// Quit: the games window closed with no game open and nothing running.
	Quit
)

// Closed forgets window, closed while busy said whether anything runs in the server, and answers
// the game it showed when no other window shows it now (the server may let that game go; "" for
// none) and what follows.
func (w *Windows) Closed(window string, busy bool) (release string, after After) {
	w.mu.Lock()
	defer w.mu.Unlock()
	game, ok := w.shows[window]
	if !ok {
		return "", Nothing
	}
	delete(w.shows, window)
	w.front = slices.DeleteFunc(w.front, func(name string) bool { return name == window })
	if game != Games && !slices.Contains(w.shown(), game) {
		release = game
	}
	if len(w.shown()) > 0 {
		return release, Nothing
	}
	switch {
	case busy:
		return release, HideAll
	case game == Games:
		return release, Quit
	default:
		return release, ShowGames
	}
}

// Address is the page a window on game loads from the server at base ("http://host:port/"): the
// games page for the games window, the game's own address for a game (/games/<id>/).
func Address(base, game string) string {
	if game == Games {
		return base
	}
	return base + "games/" + url.PathEscape(game) + "/"
}

// Valid says whether id can name a game in a message: not empty, not too long, no control
// characters and no slash (it becomes one segment of an address).
func Valid(id string) bool {
	if id == "" || len(id) > 200 {
		return false
	}
	for _, r := range id {
		if r < 0x20 || r == 0x7f || r == '/' || r == '\\' {
			return false
		}
	}
	return true
}

// kept is windows.json's shape.
type kept struct {
	Games []string `json:"games"`
}

// Keep writes games (those shown in a window) to home's windows.json, replacing it whole.
func Keep(home string, games []string) error {
	if games == nil {
		games = []string{}
	}
	raw, err := json.Marshal(kept{Games: games})
	if err != nil {
		return err
	}
	path := filepath.Join(home, File)
	if err := os.WriteFile(path+".tmp", raw, 0o644); err != nil {
		return err
	}
	return os.Rename(path+".tmp", path)
}

// lockFile is where the server workbench-mcp goes to keeps its port in the home (asset_workbench's
// desktop.py, scripts/run-window.py).
const lockFile = "desktop.lock"

// KeepFor is Keep for a window whose server is at address ("" for none yet), only while that is the
// server workbench-mcp goes to, or there is none: a development window beside the installed app
// (`task run`) shares its home, and must not name its own games as the installed app's.
func KeepFor(home, address string, games []string) error {
	if held := lockedPort(home); held != "" && held != port(address) {
		return nil
	}
	return Keep(home, games)
}

// lockedPort is the port desktop.lock in home names, or "" when it names none.
func lockedPort(home string) string {
	raw, err := os.ReadFile(filepath.Join(home, lockFile))
	if err != nil {
		return ""
	}
	held := strings.TrimSpace(string(raw))
	if _, err := strconv.ParseUint(held, 10, 16); err != nil {
		return ""
	}
	return held
}

func port(address string) string {
	at, err := url.Parse(address)
	if err != nil {
		return ""
	}
	return at.Port()
}

// Kept is the games windows.json in home names; none when there is no such file.
func Kept(home string) []string {
	raw, err := os.ReadFile(filepath.Join(home, File))
	if err != nil {
		return nil
	}
	var read kept
	if json.Unmarshal(raw, &read) != nil {
		return nil
	}
	return read.Games
}
