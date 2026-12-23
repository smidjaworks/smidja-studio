//go:build !linux || purego

package main

import "github.com/wailsapp/wails/v3/pkg/application"

// nameWindow has nothing to do where Wails titles a frameless window itself.
func nameWindow(*application.WebviewWindow, string) {}
