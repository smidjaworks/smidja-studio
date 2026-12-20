//go:build !windows

package home

import (
	"path/filepath"
	"testing"
)

func TestElsewhereTheUsersFolderIsHome(t *testing.T) {
	got := Folder(env(map[string]string{"HOME": "/home/me", "USERPROFILE": "C:/Users/me"}))
	if want := filepath.Join("/home/me", ".asset-workbench"); got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}
