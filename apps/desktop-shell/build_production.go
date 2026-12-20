//go:build production

package main

import "github.com/wailsapp/wails/v3/pkg/application"

// uniqueID keeps one copy running per user; a second start shows the first one's window.
const uniqueID = "studio.smidja.desktop"

// applicationID names the app to a Linux desktop: GTK's application id, the Wayland app_id and
// X11's WM_CLASS, which the .desktop file (linux/studio.smidja.Studio.desktop) matches. It
// differs from uniqueID, the single-instance lock's own bus name.
const applicationID = "studio.smidja.Studio"

// devKeys: none in the release build (build_dev.go has the development build's).
func devKeys() map[string]func(application.Window) { return nil }
