//go:build !windows

package answer

import (
	"testing"
	"time"
)

func TestTheWaitLastsUntilAButtonAnswersLater(t *testing.T) {
	answer := Ask()
	go func() {
		time.Sleep(50 * time.Millisecond) // GTK's dialog answers after Show has returned
		Say(answer, true)
	}()
	if !Await(answer) {
		t.Fatal("a later yes was read as no")
	}
}
