//go:build !windows

package frame

// Start does nothing here: the caption's drag and the rim's resize start Windows' own loops, and
// Linux support comes later (docs/adr/0010).
func (a Ask) Start(hwnd uintptr) {}
