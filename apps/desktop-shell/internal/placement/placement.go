// Package placement keeps the window's place between starts: its normal rectangle, in physical
// pixels as Windows' GetWindowPlacement gives it, and whether it was maximised. It is kept in the
// home's window-place.json, beside the theme (internal/look). A place is used again only while
// the strip a person drags the window by is still on a screen (place_windows.go), so a window last
// on an unplugged monitor opens centred on the one there is.
package placement

import (
	"encoding/json"
	"os"
	"path/filepath"
)

const file = "window-place.json"

// Rect is a rectangle in physical pixels: left and top in, right and bottom out.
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

// Remembered is the place kept in home, and whether there is a usable one.
func Remembered(home string) (Place, bool) {
	raw, err := os.ReadFile(filepath.Join(home, file))
	if err != nil {
		return Place{}, false
	}
	var place Place
	if json.Unmarshal(raw, &place) != nil || !place.Usable() {
		return Place{}, false
	}
	return place, true
}

// Remember keeps place in home for the next start; an unusable one is not kept.
func Remember(home string, place Place) error {
	if !place.Usable() {
		return nil
	}
	raw, err := json.Marshal(place)
	if err != nil {
		return err
	}
	kept := filepath.Join(home, file)
	if err := os.WriteFile(kept+".tmp", raw, 0o644); err != nil {
		return err
	}
	return os.Rename(kept+".tmp", kept)
}
