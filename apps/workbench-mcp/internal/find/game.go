package find

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"
)

// WindowsFile is the file in the workbench home where the desktop app keeps the games shown in a
// window (desktop-shell's internal/windows, ADR 0009).
const WindowsFile = "windows.json"

// ErrNoGame is answered when the desktop app shows no game in a window and none is named.
var ErrNoGame = errors.New("no game is open in a Smidja Studio window")

// ErrUnnamed is answered for an address given (--url) with no game named: the workbench keeps no
// open game for every window, so a game route asked for without one is refused (ADR 0009).
var ErrUnnamed = errors.New("the address of the workbench alone does not say which game is meant")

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
		said[i] = Listed{ID: id, Name: labels[id]}.Said()
	}
	return strings.Join(said, ", ")
}

// labels is each listed game's name by its id, none when the workbench cannot say.
func labels(ctx context.Context, base string) map[string]string {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	games, err := listed(ctx, base)
	if err != nil {
		return nil
	}
	by := map[string]string{}
	for _, game := range games {
		by[game.ID] = game.Name
	}
	return by
}

// listed is the games the workbench at base lists (GET /projects.json), in its order.
func listed(ctx context.Context, base string) ([]Listed, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, base+"projects.json", nil)
	if err != nil {
		return nil, err
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	var answer struct {
		Entries []struct {
			ID      string `json:"id"`
			Label   string `json:"label"`
			Missing bool   `json:"missing"`
		} `json:"entries"`
	}
	if res.StatusCode != http.StatusOK || json.NewDecoder(res.Body).Decode(&answer) != nil {
		return nil, fmt.Errorf("the workbench at %s did not say its games", base)
	}
	games := make([]Listed, len(answer.Entries))
	for i, entry := range answer.Entries {
		games[i] = Listed{ID: entry.ID, Name: entry.Label, Gone: entry.Missing}
	}
	return games, nil
}
