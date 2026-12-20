package answer

import "testing"

func TestADialogClosedWithNoButtonIsNo(t *testing.T) {
	if Await(Ask()) {
		t.Fatal("no answer read as yes")
	}
}
