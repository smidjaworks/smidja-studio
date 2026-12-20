package home

import (
	"path/filepath"
	"testing"
)

func env(values map[string]string) func(string) string {
	return func(name string) string { return values[name] }
}

func TestTheSetHomeWins(t *testing.T) {
	got := Folder(env(map[string]string{"ASSET_WORKBENCH_HOME": "D:/elsewhere", userFolderVariable: "C:/Users/me"}))
	if got != "D:/elsewhere" {
		t.Fatalf("got %q", got)
	}
}

func TestOtherwiseItIsUnderTheUsersFolder(t *testing.T) {
	got := Folder(env(map[string]string{userFolderVariable: "C:/Users/me"}))
	if want := filepath.Join("C:/Users/me", ".asset-workbench"); got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}
