//go:build !windows

package placement

// Linux support comes later (docs/adr/0010): until then the window's place is not read or put
// here, and it opens where the system puts it.

// Of says nothing: where a window is is read through Windows here.
func Of(hwnd uintptr) (Place, bool) { return Place{}, false }

// OnScreen cannot say whether place is on a screen, so it is not.
func OnScreen(place Place) bool { return false }

// Put moves nothing.
func Put(hwnd uintptr, place Place) bool { return false }
