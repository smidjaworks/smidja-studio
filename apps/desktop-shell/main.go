//go:build windows

// Smidja Studio.exe: the workbench in a window of its own.
//
// It starts the bundled Python on `asset_workbench.desktop --shell --port N` inside a job that ends
// it with the window, shows a splash until the server answers, then loads the server's page into a
// WebView2 window. The page stays served by Python over HTTP; this only hosts it, keeps the tray,
// keeps one copy running, and quits the server when the window closes. See README.md and
// docs/adr/0008-desktop-window-wails-shell.md.
package main

import (
	_ "embed"
	"os"
	"path/filepath"
	"sync"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/home"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/launch"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

//go:embed splash.html
var splash string

// uniqueID keeps one copy running per user; a second start shows the first one's window.
const uniqueID = "studio.smidja.desktop"

func main() {
	os.Exit(run(launch.Parse(os.Args[1:])))
}

func run(options launch.Options) int {
	s := newShell(installFolder(), home.Folder(os.Getenv), options)
	icon, _ := os.ReadFile(filepath.Join(s.install, "icon.ico"))
	s.icon = icon
	s.app = application.New(application.Options{
		Name:        "Smidja Studio",
		Description: "Sprite and asset workbench for games",
		Icon:        icon,
		SingleInstance: &application.SingleInstanceOptions{
			UniqueID:               uniqueID,
			OnSecondInstanceLaunch: func(application.SecondInstanceData) { s.show() },
		},
		Windows: application.WindowsOptions{
			WebviewUserDataPath: webviewFolder(s.home),
		},
		RawMessageHandler: s.heard,
	})
	theme := look.Remembered(s.home)
	s.window = s.app.Window.NewWithOptions(windowOptions(theme))
	s.window.RegisterHook(events.Common.WindowClosing, s.closing)
	s.theme.Store(&theme)
	s.window.OnWindowEvent(events.Common.WindowShow, func(*application.WindowEvent) { s.paint(*s.theme.Load()) })
	s.window.OnWindowEvent(events.Common.WindowFocus, func(*application.WindowEvent) { s.seen() })
	var shown sync.Once
	firstPage := func() { shown.Do(s.placed) }
	s.window.OnWindowEvent(events.Windows.WebViewNavigationCompleted, func(*application.WindowEvent) { go firstPage() })
	s.tray(icon)
	s.app.Event.OnApplicationEvent(events.Common.ApplicationStarted, func(*application.ApplicationEvent) {
		s.paint(theme)
		time.AfterFunc(placeWait, firstPage)
		go s.serve()
	})
	if err := s.app.Run(); err != nil {
		return 1
	}
	return s.afterQuit()
}

// windowOptions paints the window in the theme the page last said, until it says one again. It
// is frameless: the page's title bar is its caption (and the splash's and the failed start's
// pages draw a strip of their own), which asks for the drag, the resize at the edges and the
// buttons (internal/frame). Windows still draws its border, shadow and rounded corners.
func windowOptions(theme look.Theme) application.WebviewWindowOptions {
	mode := application.Light
	if theme.Dark {
		mode = application.Dark
	}
	return application.WebviewWindowOptions{
		Name:             "main",
		Title:            "Smidja Studio",
		Width:            1440,
		Height:           900,
		MinWidth:         960,
		MinHeight:        600,
		Hidden:           true, // shown once put where it last was (place.go)
		HTML:             theme.Splash(splash),
		BackgroundColour: application.NewRGB(theme.App.R, theme.App.G, theme.App.B),
		Frameless:        true,
		Windows:          application.WindowsWindow{Theme: mode},
	}
}

// installFolder is where this exe is: the bundled Python is in its runtime\.
func installFolder() string {
	exe, err := os.Executable()
	if err != nil {
		return "."
	}
	return filepath.Dir(exe)
}

// webviewFolder keeps WebView2's own data in the home, which an uninstall leaves, as it leaves
// the settings and the library.
func webviewFolder(home string) string {
	folder := filepath.Join(home, "webview")
	_ = os.MkdirAll(folder, 0o755)
	return folder
}
