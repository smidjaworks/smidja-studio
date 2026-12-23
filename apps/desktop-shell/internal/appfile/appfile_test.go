package appfile

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func TestTheFileSaysWhereTheAppIsNow(t *testing.T) {
	home := filepath.Join(t.TempDir(), "home") // not made yet, as before a first start
	for _, app := range []App{{`C:\Apps\Smidja Studio\Smidja Studio.exe`, "1.0.0"}, {`D:\é\Smidja Studio.exe`, "1.1.0"}} {
		if err := Write(home, app); err != nil {
			t.Fatal(err)
		}
		raw, err := os.ReadFile(filepath.Join(home, Name))
		if err != nil {
			t.Fatal(err)
		}
		var read map[string]string
		if err := json.Unmarshal(raw, &read); err != nil {
			t.Fatal(err)
		}
		if len(read) != 2 || read["exe"] != app.Exe || read["version"] != app.Version {
			t.Errorf("got %v, want %v", read, app)
		}
	}
	left, _ := os.ReadDir(home)
	if len(left) != 1 {
		t.Errorf("the home holds %v", left)
	}
}
