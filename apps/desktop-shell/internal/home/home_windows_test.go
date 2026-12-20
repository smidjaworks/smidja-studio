package home

import (
	"path/filepath"
	"testing"
)

func TestOnWindowsTheUsersFolderIsUserprofile(t *testing.T) {
	got := Folder(env(map[string]string{"USERPROFILE": "C:/Users/me", "HOME": "C:/msys/home/me"}))
	if want := filepath.Join("C:/Users/me", ".asset-workbench"); got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}
