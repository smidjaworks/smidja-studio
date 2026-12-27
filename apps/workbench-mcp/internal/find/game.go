package find

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// WindowsFile is the file in the workbench home where the desktop app keeps the games shown in a
// window (desktop-shell's internal/windows, ADR 0009).
const WindowsFile = "windows.json"

// ErrNoGame is answered when the desktop app shows no game in a window and none is named.
var ErrNoGame = errors.New(
	"no game is open in a Smidja Studio window: open one, or name it with --game (or WORKBENCH_GAME)")

// ErrUnnamed is answered for an address given (--url) with no game named: the workbench keeps no
// open game for every window, so a game route asked for without one is refused (ADR 0009).
var ErrUnnamed = errors.New(
	"name the game the tools act on with --game <id> (or WORKBENCH_GAME)")

// Game answers which game the relay calls: the one given (--game, or WORKBENCH_GAME), else, with
// the desktop app found by its lock (fromApp), the one game it shows in a window. Several in
// windows are refused, named; none (or an app that keeps no windows.json) is ErrNoGame. An
// address given with --url and no game is ErrUnnamed.
func Game(ctx context.Context, base, given string, fromApp bool) (string, error) {
	if given == "" {
		given = os.Getenv("WORKBENCH_GAME")
	}
	if given != "" {
		return given, nil
	}
	if !fromApp {
		return "", ErrUnnamed
	}
	home, err := Home()
	if err != nil {
		return "", ErrNoGame
	}
	games, _ := shown(filepath.Join(home, WindowsFile))
	switch len(games) {
	case 1:
		return games[0], nil
	case 0:
		return "", ErrNoGame
	}
	return "", errors.New("several games are open in Smidja Studio windows (" + named(ctx, base, games) +
		"): name one with --game <id> (or WORKBENCH_GAME)")
}

// Settled is Scope for one command: the workbench is found again for every call, as one started
// again on another port is, but the game stays the one the first call was for, whatever window the
// person opens or switches meanwhile.
func Settled(url, game string) func(context.Context) (string, error) {
	return func(ctx context.Context) (string, error) {
		base, err := Base(ctx, url)
		if err != nil {
			return "", err
		}
		if game == "" {
			if game, err = gameFor(ctx, base, url, game); err != nil {
				return "", err
			}
		}
		return Scoped(base, game), nil
	}
}

// Scope is the address of the game a call goes to: the workbench's (Base, for the address url
// given, or none), and in it the game named, or the one it shows in a window (Game). Found again
// for every call.
func Scope(ctx context.Context, url, game string) (string, error) {
	base, err := Base(ctx, url)
	if err != nil {
		return "", err
	}
	named, err := gameFor(ctx, base, url, game)
	if err != nil {
		return "", err
	}
	return Scoped(base, named), nil
}

// gameFor is the game a call goes to: the one named, else the one the address given is of, else
// Game's. An address given on the command line comes before WORKBENCH_GAME, one in WORKBENCH_URL
// after it.
func gameFor(ctx context.Context, base, url, game string) (string, error) {
	kept := os.Getenv("WORKBENCH_URL")
	if game == "" && url != "" {
		_, game, _ = address(url)
	} else if game == "" && kept != "" && os.Getenv("WORKBENCH_GAME") == "" {
		_, game, _ = address(kept)
	}
	return Game(ctx, base, game, url == "" && kept == "")
}

// Scoped is the address the relay calls for game under base: the game's own prefix
// (/games/<id>/, ADR 0009), or base itself for no game.
func Scoped(base, game string) string {
	if game == "" {
		return base
	}
	return base + "games/" + url.PathEscape(game) + "/"
}

// shown reads the games windows.json names, and whether there is such a file.
func shown(path string) ([]string, bool) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, false
	}
	var kept struct {
		Games []string `json:"games"`
	}
	if json.Unmarshal(raw, &kept) != nil {
		return nil, false
	}
	return kept.Games, true
}

// named is each game as "id (its name)" when the workbench's list of games says its name.
func named(ctx context.Context, base string, games []string) string {
	labels := labels(ctx, base)
	said := make([]string, len(games))
	for i, id := range games {
		said[i] = id
		if label := labels[id]; label != "" {
			said[i] = id + " (" + label + ")"
		}
	}
	return strings.Join(said, ", ")
}

// labels is each listed game's name by its id (GET /projects.json), none when it cannot say.
func labels(ctx context.Context, base string) map[string]string {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, base+"projects.json", nil)
	if err != nil {
		return nil
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil
	}
	defer res.Body.Close()
	var listed struct {
		Entries []struct {
			ID    string `json:"id"`
			Label string `json:"label"`
		} `json:"entries"`
	}
	if res.StatusCode != http.StatusOK || json.NewDecoder(res.Body).Decode(&listed) != nil {
		return nil
	}
	by := map[string]string{}
	for _, entry := range listed.Entries {
		by[entry.ID] = entry.Label
	}
	return by
}
