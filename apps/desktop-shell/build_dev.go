//go:build windows && !production

package main

import "github.com/wailsapp/wails/v3/pkg/application"

// uniqueID keeps one copy running per user; a second start shows the first one's window. The
// development build's is its own, so `task run` opens beside an installed Smidja Studio.
const uniqueID = "studio.smidja.desktop.dev"

// devKeys are a development build's keys (`task shell:build:dev`, what `task run` builds): F12
// opens WebView2's DevTools, F5 and Ctrl+R load the page again. Wails turns the browser's own
// keys off, and the release build (-tags production) has neither DevTools nor these.
func devKeys() map[string]func(application.Window) {
	reload := func(window application.Window) { window.Reload() }
	return map[string]func(application.Window){
		"F12":    func(window application.Window) { window.OpenDevTools() },
		"F5":     reload,
		"Ctrl+R": reload,
	}
}
