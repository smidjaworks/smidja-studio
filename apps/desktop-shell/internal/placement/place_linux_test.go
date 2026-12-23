package placement

import "testing"

type window struct {
	maximised bool
	bounds    Rect
	screens   []Rect
	moved     bool
}

func (w *window) IsMaximised() bool { return w.maximised }
func (w *window) Bounds() Rect      { return w.bounds }
func (w *window) Screens() []Rect   { return w.screens }

func (w *window) Resize(width, height int) {
	w.bounds.Right, w.bounds.Bottom = w.bounds.Left+int32(width), w.bounds.Top+int32(height)
}

func (w *window) Move(left, top int) {
	w.moved = true
	width, height := w.bounds.Right-w.bounds.Left, w.bounds.Bottom-w.bounds.Top
	w.bounds = Rect{Left: int32(left), Top: int32(top), Right: int32(left) + width, Bottom: int32(top) + height}
}

var (
	left  = Rect{Right: 1920, Bottom: 1080}
	right = Rect{Left: 1920, Right: 3840, Bottom: 1080}
)

func TestAWindowGoesBackToItsPlaceOnceItShows(t *testing.T) {
	place := Place{Normal: Rect{Left: 2000, Top: 100, Right: 3200, Bottom: 900}}
	w := &window{screens: []Rect{left, right}}
	if !Put(w, place) || w.moved {
		t.Fatalf("moved %v before it shows", w.moved)
	}
	Shown(w, place)
	if got, ok := Of(w); !ok || got != place {
		t.Fatalf("got %+v, %v; want %+v", got, ok, place)
	}
}

func TestAPlaceOnAScreenThatIsGoneKeepsOnlyTheSize(t *testing.T) {
	place := Place{Normal: Rect{Left: 2000, Top: 100, Right: 3200, Bottom: 900}}
	w := &window{screens: []Rect{left}}
	Put(w, place)
	Shown(w, place)
	if w.moved || w.bounds.Right != 1200 || w.bounds.Bottom != 800 {
		t.Fatalf("got %+v, moved %v", w.bounds, w.moved)
	}
}

func TestAMaximisedWindowKeepsTheSizeItGoesBackTo(t *testing.T) {
	home := t.TempDir()
	normal := Rect{Left: 40, Top: 60, Right: 1240, Bottom: 860}
	if err := Remember(home, "fox", Place{Normal: normal}); err != nil {
		t.Fatal(err)
	}
	place, ok := Of(&window{maximised: true, bounds: left})
	if !ok {
		t.Fatal("a maximised window has no place")
	}
	if err := Remember(home, "fox", place); err != nil {
		t.Fatal(err)
	}
	if got, _ := Remembered(home, "fox"); got != (Place{Normal: normal, Maximised: true}) {
		t.Fatalf("got %+v", got)
	}
}
