//go:build linux && !purego

package main

/*
#cgo pkg-config: gtk4
#include <gtk/gtk.h>
*/
import "C"

import (
	"unsafe"

	"github.com/wailsapp/wails/v3/pkg/application"
)

// nameWindow gives the window its title. Wails gives a frameless one none on Linux, and GTK then
// says the application id wherever the desktop names the window (its bar, the overview, Alt+Tab).
func nameWindow(window *application.WebviewWindow, title string) {
	application.InvokeSync(func() {
		native := window.NativeWindow()
		if native == nil {
			return
		}
		words := C.CString(title)
		defer C.free(unsafe.Pointer(words))
		C.gtk_window_set_title((*C.GtkWindow)(native), words)
	})
}
