//go:build windows

// Smidja Studio.exe: the workbench in windows of its own.
//
// It starts the bundled Python on `asset_workbench.desktop --shell --port N` inside a job that ends
// it with the app, shows a splash until the server answers, then loads the server's games page into
// a WebView2 window, and each game the page opens into a window of its own. The page stays served
// by Python over HTTP; this only hosts it, keeps the tray, keeps one copy running, and quits the
// server when the app quits. See README.md, docs/adr/0008-desktop-window-wails-shell.md and
// docs/adr/0009-a-window-per-game.md.
package main

import (
	_ "embed"
	"os"
	"path/filepath"
	"runtime/debug"
	"strconv"
	"sync"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/home"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/launch"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/windows"
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

//go:embed splash.html
var splash string

func main() {
	os.Exit(run(launch.Parse(os.Args[1:])))
}

func run(options launch.Options) int {
	s := newShell(installFolder(), home.Folder(os.Getenv), options)
	keepCrashes(s.home)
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
			WebviewUserDataPath:   webviewFolder(s.home),
			AdditionalBrowserArgs: devtools(os.Getenv),
			// The first window is only ever hidden, and quitting is the shell's (closeWindow, Quit).
			DisableQuitOnLastWindowClosed: true,
		},
		RawMessageHandler: s.heard,
	})
	theme := look.Remembered(s.home)
	s.theme.Store(&theme)
	s.main = &shellWindow{name: mainName, window: s.app.Window.NewWithOptions(windowOptions(theme))}
	s.windows.Add(mainName, windows.Games)
	s.listen(s.main)
	var shown sync.Once
	firstPage := func() { shown.Do(s.placed) }
	s.main.window.OnWindowEvent(events.Windows.WebViewNavigationCompleted, func(*application.WindowEvent) {
		s.main.ready.Store(true)
		s.loaded()
		go firstPage()
	})
	s.tray(icon)
	s.app.Event.OnApplicationEvent(events.Common.ApplicationStarted, func(*application.ApplicationEvent) {
		s.paintFrame(s.main, theme)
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
		Name:             mainName,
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
		KeyBindings:      devKeys(),
	}
}

// keepCrashes writes what the window says when it crashes (a panic in any goroutine, a fatal
// error) to <home>\logs\desktop-shell-crash.log: a windowsgui exe has no console to say it on.
func keepCrashes(home string) {
	folder := filepath.Join(home, "logs")
	if os.MkdirAll(folder, 0o755) != nil {
		return
	}
	crash, err := os.OpenFile(filepath.Join(folder, "desktop-shell-crash.log"), os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
	if err == nil {
		_ = debug.SetCrashOutput(crash, debug.CrashOptions{})
		crash.Close() // SetCrashOutput keeps its own copy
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
