//go:build !windows

package look

// Window is not asked anything here.
type Window interface{}

// Paint does nothing: the window is frameless and only Windows draws a border and a title bar of
// its own over it (DWM).
func (t Theme) Paint(Window) {}
