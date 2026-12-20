package frame

import (
	"unsafe"

	"golang.org/x/sys/windows"
)

const wmNCLButtonDown = 0x00A1

var (
	user32         = windows.NewLazySystemDLL("user32.dll")
	releaseCapture = user32.NewProc("ReleaseCapture")
	postMessage    = user32.NewProc("PostMessageW")
	getCursorPos   = user32.NewProc("GetCursorPos")
)

// Window is what a drag or a resize needs of the window here: its HWND (Wails' WebviewWindow is
// one).
type Window interface {
	NativeWindow() unsafe.Pointer
}

// Start begins a drag or a resize of window as a press on its caption or border would: the
// page's view lets go of the pointer, and the window is told the button went down at hit. Call it
// on the window's thread, while the button is held. Any other ask does nothing.
func (a Ask) Start(window Window) {
	hit, ok := a.Hit()
	if !ok {
		return
	}
	hwnd := uintptr(window.NativeWindow())
	if hwnd == 0 {
		return
	}
	var at struct{ X, Y int32 }
	getCursorPos.Call(uintptr(unsafe.Pointer(&at)))
	releaseCapture.Call()
	point := uintptr(uint16(at.X)) | uintptr(uint16(at.Y))<<16
	postMessage.Call(hwnd, wmNCLButtonDown, hit, point)
}
