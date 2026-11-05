package place

import (
	"testing"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
)

func ptr[T any](v T) *T { return &v }

func note(id string, x, y float64) contract.BoardItem {
	return contract.BoardItem{Id: id, Kind: contract.BoardItemKindNote, X: x, Y: y, W: 220, H: 140}
}

func group(id string, x, y, w, h float64) contract.BoardItem {
	return contract.BoardItem{Id: id, Kind: contract.BoardItemKindGroup, X: x, Y: y, W: w, H: h}
}

func TestAnEmptyBoardTakesTheFirstThingAtItsOrigin(t *testing.T) {
	if got := Below(nil, 220, 140); got != (Rect{0, 0, 220, 140}) {
		t.Fatal(got)
	}
}

func TestANewThingGoesBelowEverythingAtTheLeftEdge(t *testing.T) {
	items := []contract.BoardItem{note("a", 100, 0), note("b", 400, 300)}
	got := Below(items, 220, 140)
	if got.X != 100 || got.Y != 440+Gap {
		t.Fatal(got)
	}
	for _, item := range items {
		if Of(item).overlaps(got) {
			t.Fatalf("overlaps %s", item.Id)
		}
	}
}

func TestBesideMovesDownPastWhatIsInTheWay(t *testing.T) {
	near := note("a", 0, 0)
	inTheWay := note("b", 220+Gap, 0)
	got := Beside([]contract.BoardItem{near, inTheWay}, near, 220, 140)
	if got.X != 220+Gap || got.Y < 140 {
		t.Fatal(got)
	}
	if Of(inTheWay).overlaps(got) {
		t.Fatal("overlaps what was in the way")
	}
}

func TestBesideAThingInAGroupMayOverlapThatGroupOnly(t *testing.T) {
	g := group("g", -24, -44, 800, 400)
	near := note("a", 0, 0)
	near.Group = ptr("g")
	got := Beside([]contract.BoardItem{g, near}, near, 220, 140)
	if got.Y != 0 {
		t.Fatalf("moved down for its own group: %v", got)
	}
}

func TestIntoAGroupGoesUnderWhatItHoldsAndTheFrameGrows(t *testing.T) {
	g := group("g", 0, 0, 300, 250)
	member := note("a", 24, 44)
	member.Group = ptr("g")
	at, grown := Into([]contract.BoardItem{g, member}, g, 220, 140)
	if at.X != 24 || at.Y != 44+140+Gap {
		t.Fatal(at)
	}
	if !grown.holds(at.X+at.W/2, at.Y+at.H/2) || grown.bottom() < at.bottom() {
		t.Fatalf("grown %v does not hold %v", grown, at)
	}
	if grown.X != 0 || grown.Y != 0 {
		t.Fatalf("the frame moved: %v", grown)
	}
}

func TestIntoAnEmptyGroupGoesUnderItsTitle(t *testing.T) {
	g := group("g", 100, 100, 400, 260)
	at, _ := Into([]contract.BoardItem{g}, g, 220, 140)
	if at.X != 124 || at.Y != 144 {
		t.Fatal(at)
	}
}

func TestRegroupAgreesWithTheFrames(t *testing.T) {
	outer := group("outer", 0, 0, 1000, 1000)
	inner := group("inner", 0, 0, 400, 400)
	inBoth := note("a", 50, 50)    // the smaller group wins
	inOuter := note("b", 600, 600) // already right: not answered
	inOuter.Group = ptr("outer")
	gone := note("c", 2000, 2000) // claims a group it is outside of
	gone.Group = ptr("inner")
	got := Regroup([]contract.BoardItem{outer, inner, inBoth, inOuter, gone})
	if len(got) != 2 || got["a"] != "inner" || got["c"] != "" {
		t.Fatal(got)
	}
}

func TestAroundLeavesRoomForTheTitle(t *testing.T) {
	frame := Around(Rect{100, 100, 200, 100})
	if frame != (Rect{76, 56, 248, 168}) {
		t.Fatal(frame)
	}
}
