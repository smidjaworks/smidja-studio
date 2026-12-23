package pick

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestAFolderIsAskedWithoutFiles(t *testing.T) {
	ask, ok := Parse(`pick:{"id":"3","title":"open a game"}`)
	if !ok || !ask.Folder() || ask.ID != "3" || ask.Title != "open a game" {
		t.Errorf("got %+v, %v", ask, ok)
	}
}

func TestAFileIsAskedByItsEndings(t *testing.T) {
	ask, ok := Parse(`pick:{"id":"3","title":"a video","files":["mp4","mov"],"kind":"videos"}`)
	if !ok || ask.Folder() || ask.Filter() != "videos (mp4, mov)" {
		t.Errorf("got %+v, %v", ask, ok)
	}
}

func TestAnyFileIsAskedByAStar(t *testing.T) {
	ask, ok := Parse(`pick:{"id":"3","title":"a program","files":["*"],"kind":"programs"}`)
	if !ok || ask.Folder() || ask.Filter() != "programs" {
		t.Errorf("got %+v, %v", ask, ok)
	}
}

func TestAnythingElseIsNoAsk(t *testing.T) {
	for _, message := range []string{
		"", "pick:", "pick:folder", `pick:{"title":"no id"}`, `pick:{"id":"a b"}`, `open:{"id":"3"}`,
		`pick:{"id":"3","files":["*.exe;*"]}`, `pick:{"id":"3","files":[""]}`,
	} {
		if ask, ok := Parse(message); ok {
			t.Errorf("%q: read as %+v", message, ask)
		}
	}
}

func TestTheWindowOpensAtTheNearestFolderThatIsThere(t *testing.T) {
	here := t.TempDir()
	file := filepath.Join(here, "walk.mp4")
	if err := os.WriteFile(file, nil, 0o600); err != nil {
		t.Fatal(err)
	}
	for start, want := range map[string]string{
		here: here, file: here, filepath.Join(here, "not", "made"): here, "": "", "walks": "",
	} {
		if got := (Ask{Start: start}).StartFolder(); got != want {
			t.Errorf("%q: got %q, want %q", start, got, want)
		}
	}
}

func TestTheAnswerIsAnEventWithThePathAsAString(t *testing.T) {
	got := Ask{ID: "3"}.Script(`C:\games\"</script>` + "\u2028")
	want := `window.dispatchEvent(new CustomEvent("smidja:picked",{detail:{"id":"3","path":"C:\\games\\\"\u003c/script\u003e\u2028"}}))`
	if got != want {
		t.Errorf("got  %s\nwant %s", got, want)
	}
	if !strings.Contains(Ask{ID: "3"}.Script(""), `"path":""`) {
		t.Error("nothing picked is not an empty path")
	}
}
