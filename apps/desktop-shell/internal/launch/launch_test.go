package launch

import (
	"slices"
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
