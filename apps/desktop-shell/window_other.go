//go:build !windows && !linux

package main

import (
	"os"
	"syscall"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/placement"
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

// The stand-in for a system with no adapter of its own (macOS), so the window builds there.

// pageLoaded is the window's event for a page that finished loading.
var pageLoaded = events.Mac.WebViewDidFinishNavigation

func withSystemOptions(options application.Options, _ string) application.Options {
	options.DisableDefaultSignalHandler = true // endSignals are ours
	return options
}

func withSystemWindow(options application.WebviewWindowOptions, _ bool) application.WebviewWindowOptions {
	return options
}

func webviewVersion(application.EnvironmentInfo) string { return "" }

func placed(window *application.WebviewWindow) placement.Window { return window }

func endSignals() []os.Signal { return []os.Signal{syscall.SIGTERM, syscall.SIGINT, syscall.SIGHUP} }
