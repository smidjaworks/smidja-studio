package answer

import "testing"

func TestAButtonPressedBeforeTheWaitIsRead(t *testing.T) {
	for _, yes := range []bool{true, false} {
		answer := Ask()
		Say(answer, yes)
		if got := Await(answer); got != yes {
			t.Errorf("said %v, got %v", yes, got)
		}
	}
}

func TestASecondAnswerNeverBlocks(t *testing.T) {
	answer := Ask()
	Say(answer, true)
	Say(answer, false)
	if !Await(answer) {
		t.Fatal("the first answer was lost")
	}
}
