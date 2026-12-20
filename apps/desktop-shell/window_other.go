//go:build !windows

package main

import (
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

// Linux support comes later (docs/adr/0010). Until then the window builds here with Wails' own
// defaults: no WebView2 data folder or DevTools port, no title bar theme, no webview version.

// pageLoaded is the window's event for a page that finished loading. Wails 3.1.0 has no common
// one: this is WebKitGTK's on Linux; on macOS (events.Mac.WebViewDidFinishNavigation) nothing is
// heard, and the window is shown after placeWait.
var pageLoaded = events.Linux.WindowLoadFinished

// withSystemOptions is the app's options, kept running with no window shown.
// The first window is only ever hidden, and quitting is the shell's (closeWindow, Quit).
func withSystemOptions(options application.Options, _ string) application.Options {
	options.Linux.DisableQuitOnLastWindowClosed = true
	return options
}

// withSystemWindow is the window's options as they are.
func withSystemWindow(options application.WebviewWindowOptions, _ bool) application.WebviewWindowOptions {
	return options
}

// webviewVersion is "": the webview's version is not read here yet.
func webviewVersion(application.EnvironmentInfo) string { return "" }
