//go:build windows

package main

import (
	"os/exec"

	"github.com/wailsapp/wails/v3/pkg/application"
)

// tray is the icon by the clock: the window, the page in the browser, the data folder, quit.
func (s *shell) tray(icon []byte) {
	menu := application.NewMenu()
	menu.Add("Open Smidja Studio").OnClick(func(*application.Context) { s.show() })
	menu.Add("Open in browser").OnClick(func(*application.Context) { s.openInBrowser() })
	menu.Add("Open data folder").OnClick(func(*application.Context) { s.openHome() })
	menu.AddSeparator()
	menu.Add("Quit").OnClick(func(*application.Context) { go s.askThenQuit() })

	tray := s.app.SystemTray.New()
	if icon != nil {
		tray.SetIcon(icon)
	}
	tray.SetTooltip("Smidja Studio")
	tray.SetMenu(menu)
	tray.OnClick(s.show)
}

func (s *shell) show() {
	s.window.Show()
	if s.window.IsMinimised() {
		s.window.UnMinimise()
	}
	s.window.Focus()
}

func (s *shell) openInBrowser() {
	if address := s.serverAddress(); address != "" {
		_ = s.app.Browser.OpenURL(address)
	}
}

func (s *shell) openHome() {
	_ = exec.Command("explorer.exe", s.home).Start()
}
