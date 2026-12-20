package trayicon

import (
	"bytes"
	"image"
	"image/color"
	"image/draw"
	"image/png"
	"testing"
)

var plain = color.NRGBA{0x14, 0x16, 0x1a, 0xff}

func square(t *testing.T, side int) []byte {
	t.Helper()
	picture := image.NewNRGBA(image.Rect(0, 0, side, side))
	for y := range side {
		for x := range side {
			picture.SetNRGBA(x, y, plain)
		}
	}
	var out bytes.Buffer
	if err := png.Encode(&out, picture); err != nil {
		t.Fatal(err)
	}
	return out.Bytes()
}

func icon(t *testing.T, sides ...int) []byte {
	t.Helper()
	var entries []entry
	for _, side := range sides {
		entries = append(entries, entry{width: side, data: square(t, side)})
	}
	return write(entries)
}

func decoded(t *testing.T, data []byte) *image.NRGBA {
	t.Helper()
	picture, err := png.Decode(bytes.NewReader(data))
	if err != nil {
		t.Fatal(err)
	}
	canvas := image.NewNRGBA(picture.Bounds())
	draw.Draw(canvas, canvas.Bounds(), picture, picture.Bounds().Min, draw.Src)
	return canvas
}

func TestEachImageWearsTheDotInItsLowerRightCorner(t *testing.T) {
	dotted, err := Dotted(icon(t, 16, 32, 256), Ok)
	if err != nil {
		t.Fatal(err)
	}
	entries, err := read(dotted)
	if err != nil || len(entries) != 3 {
		t.Fatalf("read back %d entries, err %v", len(entries), err)
	}
	for _, e := range entries {
		canvas := decoded(t, e.data)
		side := canvas.Bounds().Dx()
		if side != e.width {
			t.Errorf("a %d-wide entry holds a %d-wide image", e.width, side)
		}
		centre := side - int(float64(side)*0.23)
		if got := canvas.NRGBAAt(centre, centre); got != Ok {
			t.Errorf("%d: the dot's middle is %v", side, got)
		}
		if got := canvas.NRGBAAt(1, 1); got != plain {
			t.Errorf("%d: the upper left corner changed to %v", side, got)
		}
		if got := canvas.NRGBAAt(side-1, 0); got != plain {
			t.Errorf("%d: the upper right corner changed to %v", side, got)
		}
	}
}

func TestTheDotsDiffer(t *testing.T) {
	base := icon(t, 32)
	seen := map[string]bool{}
	for _, colour := range []color.NRGBA{Ok, Warn, Danger} {
		dotted, err := Dotted(base, colour)
		if err != nil {
			t.Fatal(err)
		}
		seen[string(dotted)] = true
	}
	if len(seen) != 3 {
		t.Errorf("three colours made %d icons", len(seen))
	}
}

func TestTheImageNearestTheSizeIsTaken(t *testing.T) {
	ico := icon(t, 16, 32, 64, 256)
	for side, want := range map[int]int{16: 16, 20: 32, 64: 64, 100: 256, 512: 256} {
		data, err := PNG(ico, side)
		if err != nil {
			t.Fatal(err)
		}
		if got := decoded(t, data).Bounds().Dx(); got != want {
			t.Errorf("for %d: got %d wide, want %d", side, got, want)
		}
	}
}

func TestWhatIsNotAnIconIsRefused(t *testing.T) {
	for name, data := range map[string][]byte{
		"empty":   nil,
		"a png":   square(t, 16),
		"cut off": icon(t, 16)[:20],
		"no png":  write([]entry{{width: 16, data: []byte("BM not a png")}}),
	} {
		if _, err := Dotted(data, Ok); err == nil {
			t.Errorf("%s: dotted", name)
		}
	}
}

func TestAPNGWearsTheDotToo(t *testing.T) {
	dotted, err := DottedPNG(square(t, 64), Danger)
	if err != nil {
		t.Fatal(err)
	}
	canvas := decoded(t, dotted)
	side := canvas.Bounds().Dx()
	centre := side - int(float64(side)*0.23)
	if got := canvas.NRGBAAt(centre, centre); got != Danger {
		t.Errorf("the dot's middle is %v", got)
	}
	if got := canvas.NRGBAAt(1, 1); got != plain {
		t.Errorf("the upper left corner changed to %v", got)
	}
	if _, err := DottedPNG([]byte("not a png"), Ok); err == nil {
		t.Error("not a PNG was dotted")
	}
}
