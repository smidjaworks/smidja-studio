// Package look is the window's own colours, taken from the page's theme so the title bar and the
// splash match what is painted under them. The page says its theme (lib/shell.ts) as
//
//	theme:<dark|light>:<app>:<bar>:<text>:<border>
//
// with the colours as #rrggbb: its `--bg-app`, `--bg-bar`, `--text-primary` and `--border-strong`.
// The last one heard is kept in the home, so the next start is painted right from its first frame.
package look

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

// RGB is a colour.
type RGB struct{ R, G, B uint8 }

// Hex is the colour as #rrggbb.
func (c RGB) Hex() string {
	return "#" + strings.ToLower(hexByte(c.R)+hexByte(c.G)+hexByte(c.B))
}

func hexByte(b uint8) string {
	s := strconv.FormatUint(uint64(b), 16)
	if len(s) == 1 {
		return "0" + s
	}
	return s
}

// ColorRef is the colour as Windows wants it, 0x00BBGGRR.
func (c RGB) ColorRef() uint32 {
	return uint32(c.R) | uint32(c.G)<<8 | uint32(c.B)<<16
}

// Theme is what the window paints: its title bar (caption, text, border) and, behind the page,
// the app's background.
type Theme struct {
	Dark    bool
	App     RGB
	Caption RGB
	Text    RGB
	Border  RGB
}

// Dusk is plum dusk, the page's theme until the person picks another (style.css).
var Dusk = Theme{
	Dark:    true,
	App:     RGB{0x2a, 0x22, 0x26},
	Caption: RGB{0x2f, 0x26, 0x2a},
	Text:    RGB{0xf2, 0xe6, 0xdf},
	Border:  RGB{0x4a, 0x3c, 0x40},
}

// Parse reads the part of a `theme:` message after the prefix.
func Parse(said string) (Theme, bool) {
	parts := strings.Split(said, ":")
	if len(parts) != 5 || (parts[0] != "dark" && parts[0] != "light") {
		return Theme{}, false
	}
	var colours [4]RGB
	for i, part := range parts[1:] {
		colour, ok := parseHex(part)
		if !ok {
			return Theme{}, false
		}
		colours[i] = colour
	}
	return Theme{Dark: parts[0] == "dark", App: colours[0], Caption: colours[1], Text: colours[2], Border: colours[3]}, true
}

func parseHex(text string) (RGB, bool) {
	text = strings.TrimSpace(text)
	if len(text) != 7 || text[0] != '#' {
		return RGB{}, false
	}
	value, err := strconv.ParseUint(text[1:], 16, 32)
	if err != nil {
		return RGB{}, false
	}
	return RGB{uint8(value >> 16), uint8(value >> 8), uint8(value)}, true
}

// String is the theme as the page says it, after `theme:`.
func (t Theme) String() string {
	mode := "light"
	if t.Dark {
		mode = "dark"
	}
	return strings.Join([]string{mode, t.App.Hex(), t.Caption.Hex(), t.Text.Hex(), t.Border.Hex()}, ":")
}

const file = "window-theme.json"

type saved struct {
	Theme string `json:"theme"`
}

// Remembered is the theme last heard, kept in home, or Dusk when there is none.
func Remembered(home string) Theme {
	raw, err := os.ReadFile(filepath.Join(home, file))
	if err != nil {
		return Dusk
	}
	var kept saved
	if json.Unmarshal(raw, &kept) != nil {
		return Dusk
	}
	if theme, ok := Parse(kept.Theme); ok {
		return theme
	}
	return Dusk
}

// Remember keeps theme in home for the next start.
func Remember(home string, theme Theme) error {
	raw, err := json.Marshal(saved{Theme: theme.String()})
	if err != nil {
		return err
	}
	// Through a file of its own and a rename: a start never reads one half written.
	kept := filepath.Join(home, file)
	if err := os.WriteFile(kept+".tmp", raw, 0o644); err != nil {
		return err
	}
	return os.Rename(kept+".tmp", kept)
}

// Splash is the splash page with the theme's colours in place of its placeholders.
func (t Theme) Splash(page string) string {
	return strings.NewReplacer("__APP__", t.App.Hex(), "__TEXT__", t.Text.Hex(), "__MUTED__", t.Muted().Hex()).Replace(page)
}

// Muted is the text's quieter colour: halfway between the text and the app's background.
func (t Theme) Muted() RGB {
	return RGB{mix(t.Text.R, t.App.R), mix(t.Text.G, t.App.G), mix(t.Text.B, t.App.B)}
}

// Brand is the theme's --accent-brand and the --accent-brand-text written on it (style.css): plum
// dusk's own, or the one light and dark share. The page does not say it, so it is known by the
// background: dusk's is the only one with dusk's --bg-app.
func (t Theme) Brand() (fill, text RGB) {
	if t.App == Dusk.App {
		return RGB{0xf0, 0x8a, 0x4b}, RGB{0x1f, 0x12, 0x08}
	}
	return RGB{0xe2, 0x79, 0x3f}, RGB{0x1a, 0x12, 0x00}
}

// mix is halfway between a and b.
func mix(a, b uint8) uint8 { return uint8((uint16(a) + uint16(b)) / 2) }
