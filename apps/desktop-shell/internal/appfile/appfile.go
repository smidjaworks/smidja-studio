// Package appfile says where the app is: the home's desktop-app.json, written at each start, by
// which the Godot addon finds the program to start.
package appfile

import (
	"encoding/json"
	"os"
	"path/filepath"
)

// Name is the file in the home.
const Name = "desktop-app.json"

// App is the file's shape.
type App struct {
	Exe     string `json:"exe"`
	Version string `json:"version"`
}

// Stands says whether home's file names a program that is still there.
func Stands(home string) bool {
	raw, err := os.ReadFile(filepath.Join(home, Name))
	if err != nil {
		return false
	}
	var app App
	if json.Unmarshal(raw, &app) != nil || app.Exe == "" {
		return false
	}
	_, err = os.Stat(app.Exe)
	return err == nil
}

// Write replaces home's file whole, so a reader never sees half of one.
func Write(home string, app App) error {
	raw, err := json.Marshal(app)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(home, 0o755); err != nil {
		return err
	}
	path := filepath.Join(home, Name)
	if err := os.WriteFile(path+".tmp", raw, 0o644); err != nil {
		return err
	}
	return os.Rename(path+".tmp", path)
}
