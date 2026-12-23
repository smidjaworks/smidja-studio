// Package placement keeps each window's place between starts: its normal rectangle, as
// the system gives it (Windows: physical pixels, GetWindowPlacement), and whether it was maximised. A place is kept by
// game (ADR 0009: a window per game, and the games window, whose game is ""), in the home's
// window-places.json, beside the theme (internal/look). The one window's place of before,
// window-place.json, is still read for a window with no place of its own (a guide's film writes it
// too). A place is used again only while
// the strip a person drags the window by is still on a screen (each system's own place_*.go), so a window last
// on an unplugged monitor opens centred on the one there is.
package placement

import (
	"encoding/json"
	"os"
	"path/filepath"
)

const (
	file    = "window-places.json"
	oneFile = "window-place.json" // the one window's, before a window per game; read only
)

// places is window-places.json's shape: the games window's place and each game's.
type places struct {
	Games *Place           `json:"games,omitempty"`
	Game  map[string]Place `json:"game,omitempty"`
}

// Rect is a rectangle in the system's units: left and top in, right and bottom out.
type Rect struct {
	Left   int32 `json:"left"`
	Top    int32 `json:"top"`
	Right  int32 `json:"right"`
	Bottom int32 `json:"bottom"`
}

// Place is where the window was: its normal rectangle and whether it was maximised over it.
type Place struct {
	Normal    Rect `json:"normal"`
	Maximised bool `json:"maximised"`
}

// The smallest and largest window a kept place may give (the window's own minimum is 960 × 600
// at 100 %; smaller is a place written by something else).
const (
	smallest = 320
	largest  = 32000
)

// first is the size a window has before it is given another (main.go's windowOptions).
var first = Rect{Right: 1440, Bottom: 900}

// Usable says whether the place is a window that could be: not empty, not absurd.
func (p Place) Usable() bool {
	width, height := p.Normal.Right-p.Normal.Left, p.Normal.Bottom-p.Normal.Top
	return width >= smallest && height >= smallest/2 && width <= largest && height <= largest
}

// Grip is the strip the window is dragged by: the top of its title bar, inset from the corners,
// which has to be on a screen for the window to be moved back where it can be seen.
func (r Rect) Grip() Rect {
	const inset, height = 48, 32
	return Rect{Left: r.Left + inset, Top: r.Top, Right: r.Right - inset, Bottom: r.Top + height}
}

// Remembered is the place kept in home for game's window ("" the games window), and whether there
// is a usable one; else the one window's place of before, when there is that.
func Remembered(home, game string) (Place, bool) {
	kept := read(home)
	place, ok := kept.Game[game]
	if game == "" && kept.Games != nil {
		place, ok = *kept.Games, true
	}
	if ok && place.Usable() {
		return place, true
	}
	return one(home)
}

// one is the one window's place of before.
func one(home string) (Place, bool) {
	raw, err := os.ReadFile(filepath.Join(home, oneFile))
	if err != nil {
		return Place{}, false
	}
	var place Place
	if json.Unmarshal(raw, &place) != nil || !place.Usable() {
		return Place{}, false
	}
	return place, true
}

func read(home string) places {
	var kept places
	if raw, err := os.ReadFile(filepath.Join(home, file)); err == nil {
		_ = json.Unmarshal(raw, &kept)
	}
	return kept
}

// Remember keeps place in home for game's window ("" the games window), for the next time it
// opens; an unusable one is not kept. A maximised one that does not know its normal rectangle
// (Linux) keeps the one from before, or first.
func Remember(home, game string, place Place) error {
	if place.Maximised && place.Normal == (Rect{}) {
		place.Normal = first
		if before, ok := Remembered(home, game); ok {
			place.Normal = before.Normal
		}
	}
	if !place.Usable() {
		return nil
	}
	kept := read(home)
	if game == "" {
		kept.Games = &place
	} else {
		if kept.Game == nil {
			kept.Game = map[string]Place{}
		}
		kept.Game[game] = place
	}
	raw, err := json.Marshal(kept)
	if err != nil {
		return err
	}
	path := filepath.Join(home, file)
	if err := os.WriteFile(path+".tmp", raw, 0o644); err != nil {
		return err
	}
	return os.Rename(path+".tmp", path)
}
