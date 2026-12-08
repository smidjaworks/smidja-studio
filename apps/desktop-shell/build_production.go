//go:build windows && production

package main

import "github.com/wailsapp/wails/v3/pkg/application"

// uniqueID keeps one copy running per user; a second start shows the first one's window.
const uniqueID = "studio.smidja.desktop"

// devKeys: none in the release build (build_dev.go has the development build's).
func devKeys() map[string]func(application.Window) { return nil }
