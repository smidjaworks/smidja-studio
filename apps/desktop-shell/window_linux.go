package main

import (
	"os"
	"syscall"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/placement"
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

// pageLoaded is the window's event for a page that finished loading: WebKitGTK's.
var pageLoaded = events.Linux.WindowLoadFinished

// withSystemOptions is the app's options with the names the desktop knows it by: its application
// id and program name (the Wayland app_id), so its windows group under the .desktop file's icon;
// kept running with no window shown. The first window is only ever hidden, and quitting is the
// shell's (closeWindow, Quit).
func withSystemOptions(options application.Options, _ string) application.Options {
	options.Linux = application.LinuxOptions{
		ApplicationID: applicationID, ProgramName: applicationID, DisableQuitOnLastWindowClosed: true,
	}
	options.DisableDefaultSignalHandler = true // it quits before the place is kept; endSignals are ours
	return options
}

// withSystemWindow is the window's options as they are: a frameless window has no title bar to theme.
func withSystemWindow(options application.WebviewWindowOptions, _ bool) application.WebviewWindowOptions {
	return options
}

// webviewVersion is WebKitGTK's version for the copied details, or "" when Wails cannot say.
func webviewVersion(info application.EnvironmentInfo) string {
	if webview, _ := info.PlatformInfo["webkitgtk6-runtime"].(string); webview != "" {
		return "WebKitGTK " + webview
	}
	return ""
}

// placed is the window as placement asks it here.
func placed(window *application.WebviewWindow) placement.Window { return gtkWindow{window} }

type gtkWindow struct{ *application.WebviewWindow }

func (w gtkWindow) Bounds() placement.Rect { return edges(w.WebviewWindow.Bounds()) }

func (w gtkWindow) Resize(width, height int) { w.SetSize(width, height) }

func (w gtkWindow) Move(left, top int) { w.SetPosition(left, top) }

// Screens are in physical pixels, as X11 gives and takes a window's position.
func (w gtkWindow) Screens() []placement.Rect {
	var screens []placement.Rect
	for _, screen := range application.Get().Screen.GetAll() {
		screens = append(screens, edges(screen.PhysicalBounds))
	}
	return screens
}

func edges(r application.Rect) placement.Rect {
	return placement.Rect{Left: int32(r.X), Top: int32(r.Y), Right: int32(r.X + r.Width), Bottom: int32(r.Y + r.Height)}
}

// endSignals are what ends the window from outside: a logout or a shutdown (SIGHUP, SIGTERM), a
// kill, Ctrl+C in a terminal. Each stops the server and quits as the tray's Quit does, asking
// nothing.
func endSignals() []os.Signal { return []os.Signal{syscall.SIGTERM, syscall.SIGINT, syscall.SIGHUP} }
