package traystate

import "testing"

func TestTheServerIsSaidSilentOnlyAfterEnoughUnansweredAsksInARow(t *testing.T) {
	var s Silence
	for i := 1; i < SilentReads; i++ {
		if s.Heard(false) {
			t.Fatalf("silent after %d asks", i)
		}
	}
	if !s.Heard(false) {
		t.Fatal("not silent after SilentReads asks")
	}
	if s.Heard(true) {
		t.Fatal("still silent after an answer")
	}
	if s.Heard(false) {
		t.Fatal("one unanswered ask after an answer is not silence")
	}
}

func TestNotAnsweringIsRedAndOffersARestartOnlyWhereItCan(t *testing.T) {
	if got := NotAnswering(true); got.Tone != Failed || !got.Restart || got.Words != "the server does not answer" {
		t.Errorf("got %+v", got)
	}
	if NotAnswering(false).Restart {
		t.Error("a restart offered for a server the window did not start")
	}
}
