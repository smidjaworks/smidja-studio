package update

import (
	"errors"
	"os"
	"path/filepath"
	"slices"
	"testing"
)

func pendingNaming(t *testing.T, content string) string {
	t.Helper()
	home := t.TempDir()
	folder := filepath.Join(home, "updates")
	if err := os.MkdirAll(folder, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(folder, "pending.txt"), []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	return home
}

func TestThePendingSetupIsInTheUpdatesFolderAndTheNoteIsGone(t *testing.T) {
	home := pendingNaming(t, "SmidjaStudio-Setup-1.2.0.exe\r\n")

	setup, err := Pending(home)

	if err != nil {
		t.Fatal(err)
	}
	if want := filepath.Join(home, "updates", "SmidjaStudio-Setup-1.2.0.exe"); setup != want {
		t.Fatalf("got %q, want %q", setup, want)
	}
	if _, err := os.Stat(filepath.Join(home, "updates", "pending.txt")); !os.IsNotExist(err) {
		t.Fatal("pending.txt is still there")
	}
}

func TestANameThatIsNotAPlainSetupIsRefused(t *testing.T) {
	for _, name := range []string{
		"", "setup.exe", "SmidjaStudio-Setup-1.0.0.msi", `..\SmidjaStudio-Setup-1.exe`,
		"SmidjaStudio-Setup-1..0.exe", "SmidjaStudio-Setup-1.0.exe /DIR=C:\\", "SmidjaStudio-Setup-ž.exe",
		"SmidjaStudio-Setup-" + string(make([]byte, 120)) + ".exe",
	} {
		if _, err := Pending(pendingNaming(t, name)); !errors.Is(err, ErrNoSetup) {
			t.Errorf("%q: got %v, want ErrNoSetup", name, err)
		}
	}
}

func TestNoNoteNamesNoSetup(t *testing.T) {
	if _, err := Pending(t.TempDir()); !errors.Is(err, ErrNoSetup) {
		t.Fatalf("got %v", err)
	}
}

func TestTheSetupRunsQuietAndStartsTheAppAgain(t *testing.T) {
	setup := filepath.Join("C:/home/updates", "SmidjaStudio-Setup-1.2.0.exe")

	command := Command(setup)

	for _, flag := range []string{"/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS", "/relaunch=yes", "/LOG=" + setup + ".log"} {
		if !slices.Contains(command.Args, flag) {
			t.Errorf("%v lacks %s", command.Args, flag)
		}
	}
	if command.Dir != filepath.Dir(setup) {
		t.Errorf("runs in %q", command.Dir)
	}
}
