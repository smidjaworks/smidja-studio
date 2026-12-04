package placement

import (
	"unsafe"

	"golang.org/x/sys/windows"
)

// windowPlacement is WINDOWPLACEMENT (winuser.h).
type windowPlacement struct {
	length  uint32
	flags   uint32
	showCmd uint32
	minimum [2]int32
	maximum [2]int32
	normal  Rect
}

const (
	swHide              = 0
	swShowMinimised     = 2
	swShowMaximised     = 3
	wpfRestoreMaximised = 2
	monitorDefaultNull  = 0
)

var (
	user32             = windows.NewLazySystemDLL("user32.dll")
	getWindowPlacement = user32.NewProc("GetWindowPlacement")
	setWindowPlacement = user32.NewProc("SetWindowPlacement")
	monitorFromRect    = user32.NewProc("MonitorFromRect")
)

// Of is where the window hwnd is now, and whether Windows could say.
func Of(hwnd uintptr) (Place, bool) {
	if hwnd == 0 {
		return Place{}, false
	}
	placement := windowPlacement{length: uint32(unsafe.Sizeof(windowPlacement{}))}
	if ok, _, _ := getWindowPlacement.Call(hwnd, uintptr(unsafe.Pointer(&placement))); ok == 0 {
		return Place{}, false
	}
	maximised := placement.showCmd == swShowMaximised ||
		(placement.showCmd == swShowMinimised && placement.flags&wpfRestoreMaximised != 0)
	return Place{Normal: placement.normal, Maximised: maximised}, true
}

// OnScreen says whether a window at place could be dragged: its grip is on some screen now.
func OnScreen(place Place) bool {
	grip := place.Normal.Grip()
	monitor, _, _ := monitorFromRect.Call(uintptr(unsafe.Pointer(&grip)), monitorDefaultNull)
	return monitor != 0
}

// Put moves the hidden window hwnd to place's normal rectangle, leaving it hidden: maximising and
// showing it are the window's own (Wails), so its state stays its own.
func Put(hwnd uintptr, place Place) bool {
	if hwnd == 0 || !OnScreen(place) {
		return false
	}
	placement := windowPlacement{
		length:  uint32(unsafe.Sizeof(windowPlacement{})),
		showCmd: swHide,
		normal:  place.Normal,
	}
	ok, _, _ := setWindowPlacement.Call(hwnd, uintptr(unsafe.Pointer(&placement)))
	return ok != 0
}
