//go:build !windows && !linux

package placement

// The stand-in for a system with no adapter of its own (macOS): the window opens where the system
// puts it.

// Window is not asked anything here.
type Window interface{}

// Of says nothing.
func Of(Window) (Place, bool) { return Place{}, false }

// Put moves nothing.
func Put(Window, Place) bool { return false }

// Shown moves nothing.
func Shown(Window, Place) {}
