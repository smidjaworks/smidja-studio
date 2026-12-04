package look

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestTheThemeThePageSaysIsRead(t *testing.T) {
	theme, ok := Parse("light:#f4f4f2:#FFFFFF:#1c1d1f:#d4d5d2")

	if !ok || theme.Dark {
		t.Fatalf("got %+v, %v", theme, ok)
	}
	if theme.Caption != (RGB{0xff, 0xff, 0xff}) || theme.Text != (RGB{0x1c, 0x1d, 0x1f}) {
		t.Fatalf("got %+v", theme)
	}
	if again, _ := Parse(theme.String()); again != theme {
		t.Fatalf("does not read back: %q", theme.String())
	}
}

func TestAThemeThatIsNotFiveColoursIsRefused(t *testing.T) {
	for _, said := range []string{
		"", "dark", "dim:#000000:#000000:#000000:#000000", "dark:#000000:#000000:#000000",
		"dark:#000000:#000000:#000000:#00000", "dark:#000000:#000000:#000000:red",
		"dark:#000000:#000000:#000000:#000000:#000000", "dark:#00000g:#000000:#000000:#000000",
	} {
		if theme, ok := Parse(said); ok {
			t.Errorf("%q: read as %+v", said, theme)
		}
	}
}

func TestWindowsGetsTheColourAsBGR(t *testing.T) {
	if got := (RGB{0x12, 0x34, 0x56}).ColorRef(); got != 0x00563412 {
		t.Fatalf("got %#08x", got)
	}
}

func TestTheLastThemeIsRememberedInTheHome(t *testing.T) {
	home := t.TempDir()
	if got := Remembered(home); got != Dusk {
		t.Fatalf("nothing kept: got %+v, want plum dusk", got)
	}
	light, _ := Parse("light:#f4f4f2:#ffffff:#1c1d1f:#d4d5d2")

	if err := Remember(home, light); err != nil {
		t.Fatal(err)
	}

	if got := Remembered(home); got != light {
		t.Fatalf("got %+v", got)
	}
	os.WriteFile(filepath.Join(home, file), []byte("garbled"), 0o644)
	if got := Remembered(home); got != Dusk {
		t.Fatalf("garbled: got %+v", got)
	}
}

func TestTheSplashIsPaintedInTheTheme(t *testing.T) {
	page := Dusk.Splash("body { background: __APP__; color: __TEXT__; } .note { color: __MUTED__; }")

	if strings.Contains(page, "__") || !strings.Contains(page, "#2a2226") || !strings.Contains(page, "#f2e6df") {
		t.Fatalf("got %q", page)
	}
}

func TestTheBrandFollowsTheTheme(t *testing.T) {
	if fill, _ := Dusk.Brand(); fill.Hex() != "#f08a4b" {
		t.Errorf("dusk: %s", fill.Hex())
	}
	light, _ := Parse("light:#f4f4f2:#ffffff:#1c1d1f:#d4d5d2")
	if fill, text := light.Brand(); fill.Hex() != "#e2793f" || text.Hex() != "#1a1200" {
		t.Errorf("light: %s on %s", text.Hex(), fill.Hex())
	}
	if muted := Dusk.Muted(); muted.Hex() != "#8e8482" {
		t.Errorf("muted: %s", muted.Hex())
	}
}
