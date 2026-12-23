package launch

import (
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

func TestTheShortcutStartsItShown(t *testing.T) {
	if got := Parse(nil); got.Hidden || got.Attach != "" || len(got.Server) != 0 {
		t.Fatalf("got %+v", got)
	}
}

func TestStartingAtSignInStartsItInTheTray(t *testing.T) {
	if !Parse([]string{"--no-browser"}).Hidden {
		t.Fatal("not hidden")
	}
}

func TestAFolderGoesOnToTheServer(t *testing.T) {
	got := Parse([]string{`D:\games\meadow`, "--no-browser"})
	if !slices.Equal(got.Server, []string{`D:\games\meadow`}) || !got.Hidden {
		t.Fatalf("got %+v", got)
	}
}

func TestAttachNamesARunningServer(t *testing.T) {
	for _, args := range [][]string{{"--attach", "http://127.0.0.1:8765"}, {"--attach=http://127.0.0.1:8765/"}} {
		if got := Parse(args); got.Attach != "http://127.0.0.1:8765/" || len(got.Server) != 0 {
			t.Errorf("%v: got %+v", args, got)
		}
	}
}

func TestAGodotProjectAndAFileInItAreAskedForInEitherOrder(t *testing.T) {
	want := Open{Folder: "D:/games/fox run/", Find: "res://art/fox run.tres"}
	for _, args := range [][]string{
		{"--open", want.Folder, "--find", want.Find},
		{"--find", want.Find, "--open", want.Folder},
		{"--open=" + want.Folder, "--find=" + want.Find},
	} {
		if got := Parse(args); got.Open != want || len(got.Server) != 0 {
			t.Errorf("%v: got %+v", args, got)
		}
	}
}

func TestWhatIsOpenedNeverReachesTheServer(t *testing.T) {
	got := Parse([]string{"--open", `D:\fox`, "--other", "--find", "file:///c:/x", `D:\meadow`, "--no-browser"})
	if !slices.Equal(got.Server, []string{"--other", `D:\meadow`}) || !got.Hidden {
		t.Fatalf("got %+v", got)
	}
}

func TestAnAskWithNothingAfterItAsksNothing(t *testing.T) {
	got := Parse([]string{"--open", "--find", "res://a.png"})
	if got.Open != (Open{Find: "res://a.png"}) || len(got.Server) != 0 {
		t.Errorf("no folder: got %+v", got)
	}
	got = Parse([]string{"--open", "D:/fox", "--find"})
	if got.Open != (Open{Folder: "D:/fox"}) || len(got.Server) != 0 {
		t.Errorf("no file: got %+v", got)
	}
}

func TestOnlyAFileOfTheProjectIsFound(t *testing.T) {
	for _, path := range []string{
		"", "res://", "art/fox.png", "http://evil.example/", "javascript:alert(1)", "RES://a.png",
		"user://a.png", " res://a.png", "res://a\nb.png", "res://" + strings.Repeat("a", findLimit),
	} {
		if got := Parse([]string{"--open", "D:/fox", "--find=" + path}).Open; got != (Open{Folder: "D:/fox"}) {
			t.Errorf("%.40q: got %+v", path, got)
		}
	}
}

func TestASecondStartIsReadFromWhereItRan(t *testing.T) {
	here := t.TempDir()
	want := Open{Folder: filepath.Join(here, "fox"), Find: "res://a.png"}
	if got := Second([]string{"Smidja Studio.exe", "--open", "fox", "--find", "res://a.png"}, here); got != want {
		t.Errorf("relative: got %+v", got)
	}
	if got := Second([]string{"Smidja Studio.exe", "--open", here}, "elsewhere"); got.Folder != here {
		t.Errorf("absolute: got %+v", got)
	}
	for _, args := range [][]string{nil, {"Smidja Studio.exe"}, {"--open"}, {"Smidja Studio.exe", `D:\meadow`}} {
		if got := Second(args, here); got != (Open{}) {
			t.Errorf("%v: got %+v", args, got)
		}
	}
}
