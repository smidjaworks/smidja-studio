package godot

import (
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestAFolderIsAProjectWhenItHoldsProjectGodot(t *testing.T) {
	project := t.TempDir()
	if IsProject(project) {
		t.Fatal("an empty folder is a project")
	}
	if err := os.WriteFile(filepath.Join(project, "project.godot"), nil, 0o644); err != nil {
		t.Fatal(err)
	}
	work, other := filepath.Join(project, "smidja"), filepath.Join(project, "art")
	for _, folder := range []string{work, other} {
		if err := os.Mkdir(folder, 0o755); err != nil {
			t.Fatal(err)
		}
	}
	if !IsProject(project) || !IsProject(work) || !IsProject(work+string(filepath.Separator)) {
		t.Error("the project or its smidja folder is not one")
	}
	if IsProject(other) {
		t.Error("another folder in the project is one")
	}
}

func TestAProjectGodotThatIsAFolderIsNoProject(t *testing.T) {
	folder := t.TempDir()
	if err := os.Mkdir(filepath.Join(folder, "project.godot"), 0o755); err != nil {
		t.Fatal(err)
	}
	if IsProject(folder) {
		t.Fatal("it is one")
	}
}

func TestOnlyAFolderThatIsThereIsOne(t *testing.T) {
	folder := t.TempDir()
	if !IsFolder(folder) || IsFolder(filepath.Join(folder, "gone")) {
		t.Fatal("wrong")
	}
}

func TestTheHashNamesTheFileWhole(t *testing.T) {
	if got, want := Hash("res://art/fox run.tres"), "#/game?tab=godot&find=res%3A%2F%2Fart%2Ffox%20run.tres"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
	if Hash("") != "" {
		t.Error("nothing to find has a hash")
	}
	file := `res://a&tab=x#y+z%20é"</script>.png`
	query, err := url.ParseQuery(strings.TrimPrefix(Hash(file), "#/game?"))
	if err != nil || query.Get("find") != file || query.Get("tab") != "godot" || len(query) != 2 {
		t.Fatalf("read back as %v, %v", query, err)
	}
}

func TestTheScriptQuotesWhatItIsGiven(t *testing.T) {
	got := Script("http://127.0.0.1:8765/games/fox/", `#"; alert(1); "`)
	if !strings.Contains(got, `new URL("http://127.0.0.1:8765/games/fox/")`) || !strings.Contains(got, `hash = "#\"; alert(1); \"";`) {
		t.Fatalf("got %s", got)
	}
}
