package main

import (
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/desktop"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/placement"
	"github.com/wailsapp/wails/v3/pkg/application"
)

// The window is created hidden and shown once its first page (the splash) has loaded, moved to
// where it last was; at the latest after placeWait, should that load never be heard.
const placeWait = 3 * time.Second

// placed is the window's first page loaded (or placeWait gone by): it is put where it last was
// and shown, unless it starts hidden in the tray, where its first show does it. With no tray to
// start hidden in, it shows all the same.
func (s *shell) placed() {
	s.putOnce()
	if !s.options.Hidden || !desktop.HasTray() {
		s.show()
	}
}

// putOnce moves the still hidden window to the place kept in the home, once: only while the place
// is on a screen now (placement.OnScreen), else Windows centres it as on a first start. A place
// that was maximised is maximised by the window's first show.
func (s *shell) putOnce() {
	s.putPlace.Do(func() {
		kept, ok := placement.Remembered(s.home)
		if !ok || s.window.IsVisible() {
			return
		}
		put := false
		application.InvokeSync(func() { put = placement.Put(uintptr(s.window.NativeWindow()), kept) })
		s.maximiseOnShow.Store(put && kept.Maximised)
	})
}

// keepPlace writes where the shown window is now, for the next start; a hidden one was kept when
// it was hidden.
func (s *shell) keepPlace() {
	if !s.window.IsVisible() {
		return
	}
	var place placement.Place
	var ok bool
	application.InvokeSync(func() { place, ok = placement.Of(uintptr(s.window.NativeWindow())) })
	if ok {
		_ = placement.Remember(s.home, place)
	}
}
