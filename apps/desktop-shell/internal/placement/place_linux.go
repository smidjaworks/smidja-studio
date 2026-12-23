package placement

// Window is what a place is read from and put to here, in the desktop's own units: X11 tells and
// takes a position, Wayland neither (it says 0, 0, and a move does nothing), so there only the size
// and whether it was maximised come back.
type Window interface {
	IsMaximised() bool
	// Bounds is its position and size, as a rectangle.
	Bounds() Rect
	Resize(width, height int)
	Move(left, top int)
	// Screens are the monitors there are now.
	Screens() []Rect
}

// Of is where window is now. GTK does not say what a maximised window goes back to, so its Normal
// is empty, and Remember keeps the one from before.
func Of(window Window) (Place, bool) {
	if window.IsMaximised() {
		return Place{Maximised: true}, true
	}
	place := Place{Normal: window.Bounds()}
	return place, place.Usable()
}

// Put gives the hidden window place's size. Its position waits for Shown: GTK gives a window no
// place on the screen before it shows.
func Put(window Window, place Place) bool {
	normal := place.Normal
	window.Resize(int(normal.Right-normal.Left), int(normal.Bottom-normal.Top))
	return true
}

// Shown moves a window that has just been shown to where place was, while its grip is on a screen.
func Shown(window Window, place Place) {
	if place.Maximised || !place.Normal.Grip().on(window.Screens()) {
		return
	}
	window.Move(int(place.Normal.Left), int(place.Normal.Top))
}

// on says whether some of r is on one of the screens.
func (r Rect) on(screens []Rect) bool {
	for _, screen := range screens {
		if r.Left < screen.Right && screen.Left < r.Right && r.Top < screen.Bottom && screen.Top < r.Bottom {
			return true
		}
	}
	return false
}
