//go:build !windows

package look

// Paint does nothing here: the frame's colours are DWM's, on Windows. Linux support comes later
// (docs/adr/0010).
func (t Theme) Paint(hwnd uintptr) {}
