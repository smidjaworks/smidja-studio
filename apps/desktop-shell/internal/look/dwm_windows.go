package look

import (
	"unsafe"

	"golang.org/x/sys/windows"
)

// The DWM attributes of a window's frame (dwmapi.h). The colours need Windows 11; on Windows 10
// only dark mode takes, and the title bar is dark or light.
const (
	useImmersiveDarkMode = 20
	borderColor          = 34
	captionColor         = 35
	textColor            = 36
)

var setWindowAttribute = windows.NewLazySystemDLL("dwmapi.dll").NewProc("DwmSetWindowAttribute")

// Window is what is painted here: its HWND (Wails' WebviewWindow is one).
type Window interface {
	NativeWindow() unsafe.Pointer
}

// Paint gives window the theme's title bar. Call it on the window's thread.
func (t Theme) Paint(window Window) {
	hwnd := uintptr(window.NativeWindow())
	if hwnd == 0 || setWindowAttribute.Find() != nil {
		return
	}
	dark := uint32(0)
	if t.Dark {
		dark = 1
	}
	set(hwnd, useImmersiveDarkMode, dark)
	set(hwnd, captionColor, t.Caption.ColorRef())
	set(hwnd, textColor, t.Text.ColorRef())
	set(hwnd, borderColor, t.Border.ColorRef())
}

func set(hwnd uintptr, attribute uint32, value uint32) {
	setWindowAttribute.Call(hwnd, uintptr(attribute), uintptr(unsafe.Pointer(&value)), unsafe.Sizeof(value))
}
