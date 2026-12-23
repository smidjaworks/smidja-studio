package main

import (
	"os"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/desktop"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/pick"
)

// pick shows the system's own window for a folder or a file over the page, and hands the page the path
// picked, in the window that asked. One at a time: an ask while one is open is answered as nothing
// picked.
func (s *shell) pick(sw *shellWindow, ask pick.Ask) {
	if !s.picking.TryLock() {
		s.tellPage(sw, ask.Script(""))
		return
	}
	defer s.picking.Unlock()
	// With no folder to start in, Windows opens where this program last picked, and the first time
	// in its working folder, which would be wherever the program is installed; from
	// the person's own folder it opens in Documents.
	if own, err := os.UserHomeDir(); err == nil {
		_ = os.Chdir(own)
	}
	dialog := s.app.Dialog.OpenFile().
		SetTitle(ask.Title).
		SetDirectory(ask.StartFolder()).
		CanChooseDirectories(ask.Folder()).
		CanChooseFiles(!ask.Folder()).
		AttachToWindow(sw.window)
	if !ask.Folder() {
		dialog.AddFilter(ask.Filter(), desktop.FilePattern(ask.Files))
	}
	// An error is a cancel, or a window the system could not show: nothing was picked either way.
	path, err := dialog.PromptForSingleSelection()
	if err != nil {
		path = ""
	}
	s.tellPage(sw, ask.Script(path))
}

// tellPage runs a script in the page. Wails holds scripts back until its own runtime says it is
// ready, which the page Python serves does not have, so the window says it in its place, once.
func (s *shell) tellPage(sw *shellWindow, script string) {
	sw.pageReady.Do(func() { sw.window.HandleMessage("wails:runtime:ready") })
	sw.window.ExecJS(script)
}
