package main

import (
	"os"
	"path/filepath"
	"strconv"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/placement"
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

// pageLoaded is the window's event for a page that finished loading: WebView2's navigation
// completed.
var pageLoaded = events.Windows.WebViewNavigationCompleted

// withSystemOptions is the app's options with what WebView2 needs: its data in the home, and its
// DevTools port when one is asked for.
func withSystemOptions(options application.Options, home string) application.Options {
	options.Windows = application.WindowsOptions{
		WebviewUserDataPath:   webviewFolder(home),
		AdditionalBrowserArgs: devtools(os.Getenv),
		// The first window is only ever hidden, and quitting is the shell's (closeWindow, Quit).
		DisableQuitOnLastWindowClosed: true,
	}
	return options
}

// withSystemWindow is the window's options with Windows' own title bar theme, dark or light (DWM
// paints the theme's colours over it, look.Paint).
func withSystemWindow(options application.WebviewWindowOptions, dark bool) application.WebviewWindowOptions {
	mode := application.Light
	if dark {
		mode = application.Dark
	}
	options.Windows = application.WindowsWindow{Theme: mode}
	return options
}

// webviewVersion is WebView2's version for the copied details, or "" when Wails cannot say.
func webviewVersion(info application.EnvironmentInfo) string {
	if webview, _ := info.PlatformInfo["WebView2"].(string); webview != "" {
		return "WebView2 " + webview
	}
	return ""
}

// webviewFolder keeps WebView2's own data in the home, which an uninstall leaves, as it leaves
// the settings and the library.
func webviewFolder(home string) string {
	folder := filepath.Join(home, "webview")
	_ = os.MkdirAll(folder, 0o755)
	return folder
}

// devtools opens WebView2's DevTools port when SMIDJA_DEVTOOLS_PORT names one: the guide's
// recorder (.claude/skills/demo-record, --window) drives the page over it. Unset, as it always is
// for a person, there is none.
func devtools(getenv func(string) string) []string {
	port, err := strconv.Atoi(getenv("SMIDJA_DEVTOOLS_PORT"))
	if err != nil || port <= 0 || port > 65535 {
		return nil
	}
	return []string{"--remote-debugging-port=" + strconv.Itoa(port)}
}

// placed is the window as placement asks it here: itself, for its HWND.
func placed(window *application.WebviewWindow) placement.Window { return window }

// endSignals: none. A windowsgui exe has no console, and Windows ends it with the window's own
// messages, which Wails turns into a quit; the job ends the server.
func endSignals() []os.Signal { return nil }
