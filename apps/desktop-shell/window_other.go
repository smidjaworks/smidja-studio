//go:build !windows

package main

import (
	"os"
	"syscall"

	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

// The window on Linux (WebKitGTK through Wails), and the stand-in elsewhere: no WebView2 data
// folder or DevTools port, no title bar theme, no webview version yet.

// pageLoaded is the window's event for a page that finished loading. Wails 3.1.0 has no common
// one: this is WebKitGTK's on Linux; on macOS (events.Mac.WebViewDidFinishNavigation) nothing is
// heard, and the window is shown after placeWait.
var pageLoaded = events.Linux.WindowLoadFinished

// withSystemOptions is the app's options with the names the desktop knows it by: its application
// id and program name (the Wayland app_id), so its windows group under the .desktop file's icon;
// kept running with no window shown. The first window is only ever hidden, and quitting is the
// shell's (closeWindow, Quit).
func withSystemOptions(options application.Options, _ string) application.Options {
	options.Linux = application.LinuxOptions{
		ApplicationID: applicationID, ProgramName: applicationID, DisableQuitOnLastWindowClosed: true,
	}
	return options
}

// withSystemWindow is the window's options as they are.
func withSystemWindow(options application.WebviewWindowOptions, _ bool) application.WebviewWindowOptions {
	return options
}

// webviewVersion is "": the webview's version is not read here yet.
func webviewVersion(application.EnvironmentInfo) string { return "" }

// endSignals are what ends the window from outside: a logout or a shutdown (SIGHUP, SIGTERM), a
// kill, Ctrl+C in a terminal. Each stops the server and quits as the tray's Quit does, asking
// nothing.
func endSignals() []os.Signal { return []os.Signal{syscall.SIGTERM, syscall.SIGINT, syscall.SIGHUP} }
