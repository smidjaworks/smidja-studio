package board

import (
	"context"
	"strings"
	"testing"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/place"
)

var ctx = context.Background()

func ptr[T any](v T) *T { return &v }

func note(id, text string, x, y float64) contract.BoardItem {
	return contract.BoardItem{Id: id, Kind: contract.BoardItemKindNote, X: x, Y: y, W: 220, H: 140, Text: ptr(text)}
}

func group(id, name string, x, y, w, h float64) contract.BoardItem {
	return contract.BoardItem{Id: id, Kind: contract.BoardItemKindGroup, X: x, Y: y, W: w, H: h, Name: ptr(name)}
}

func (f *fakeWorkbench) item(t *testing.T, id string) contract.BoardItem {
	t.Helper()
	for _, item := range f.boards["1"].Items {
		if item.Id == id {
			return item
		}
	}
	t.Fatalf("no %s on the board", id)
	return contract.BoardItem{}
}

func groupOf(item contract.BoardItem) string {
	if item.Group == nil {
		return ""
	}
	return *item.Group
}

func centreIn(item, g contract.BoardItem) bool {
	cx, cy := item.X+item.W/2, item.Y+item.H/2
	return cx >= g.X && cx <= g.X+g.W && cy >= g.Y && cy <= g.Y+g.H
}

func TestANoteGoesOnTheOpenBoardBelowWhatIsThereInOneBatch(t *testing.T) {
	wb := newFake(note("a", "# Fox Girl", 0, 0))
	added, err := New(wb).AddNote(ctx, contract.AddNoteInput{Text: "# Lantern"})
	if err != nil {
		t.Fatal(err)
	}
	if added.Board != "1" || added.Rev != 4 || len(wb.batches) != 1 {
		t.Fatalf("%+v, %d batches", added, len(wb.batches))
	}
	got := wb.item(t, added.Id)
	if *got.Text != "# Lantern" || got.Y <= 140 || got.W != noteW {
		t.Fatalf("%+v", got)
	}
}

func TestAPageIsAPageSized(t *testing.T) {
	wb := newFake()
	added, _ := New(wb).AddNote(ctx, contract.AddNoteInput{Text: "# Lore", Page: ptr(true)})
	got := wb.item(t, added.Id)
	if got.Page == nil || !*got.Page || got.W != pageW {
		t.Fatalf("%+v", got)
	}
}

func TestANoteIntoAGroupIsInsideItsFrameWhichGrows(t *testing.T) {
	g := group("g", "heroes", 0, 0, 300, 250)
	member := note("a", "# Fox Girl", 24, 44)
	member.Group = ptr("g")
	wb := newFake(g, member)
	added, err := New(wb).AddNote(ctx, contract.AddNoteInput{Text: "# Rival", Group: ptr("g")})
	if err != nil {
		t.Fatal(err)
	}
	got, grown := wb.item(t, added.Id), wb.item(t, "g")
	if groupOf(got) != "g" || !centreIn(got, grown) || grown.H <= 250 {
		t.Fatalf("note %+v, group %+v", got, grown)
	}
	if groupOf(wb.item(t, "a")) != "g" {
		t.Fatal("the member left")
	}
}

func TestANoteBesideAThingInAGroupJoinsThatGroup(t *testing.T) {
	g := group("g", "heroes", -24, -44, 268, 208)
	member := note("a", "# Fox Girl", 0, 0)
	member.Group = ptr("g")
	wb := newFake(g, member)
	added, err := New(wb).AddNote(ctx, contract.AddNoteInput{Text: "# Rival", Near: ptr("a")})
	if err != nil {
		t.Fatal(err)
	}
	got, grown := wb.item(t, added.Id), wb.item(t, "g")
	if got.X <= member.X+member.W || groupOf(got) != "g" || !centreIn(got, grown) {
		t.Fatalf("note %+v, group %+v", got, grown)
	}
}

func TestAnIdNotOnTheBoardIsRefusedWithWhatToDo(t *testing.T) {
	wb := newFake(note("a", "# Fox Girl", 0, 0))
	_, err := New(wb).AddNote(ctx, contract.AddNoteInput{Text: "# x", Near: ptr("zz")})
	if err == nil || !strings.Contains(err.Error(), "read_board") {
		t.Fatal(err)
	}
	_, err = New(wb).AddNote(ctx, contract.AddNoteInput{Text: "# x", Group: ptr("a")})
	if err == nil || !strings.Contains(err.Error(), "not a group") {
		t.Fatal(err)
	}
	if len(wb.batches) != 0 {
		t.Fatal("sent")
	}
}

func TestASwatchIsSizedForItsColoursAndNamesEachOne(t *testing.T) {
	wb := newFake()
	added, err := New(wb).AddSwatch(ctx, contract.AddSwatchInput{
		Colours: []string{"#c84b2c", "#222222", "#f2e6d0", "#7a8c5a", "#30343f"}, Names: []string{"coat"},
	})
	if err != nil {
		t.Fatal(err)
	}
	got := wb.item(t, added.Id)
	if got.W != 166 || len(got.Names) != 5 || got.Names[0] != "coat" || got.Names[1] != "" {
		t.Fatalf("%+v", got)
	}
	if _, err := New(wb).AddSwatch(ctx, contract.AddSwatchInput{Colours: []string{"#000000"}, Names: []string{"a", "b"}}); err == nil {
		t.Fatal("more names than colours accepted")
	}
}

func TestAGroupHoldingThingsIsDrawnRoundThemWhereTheyAre(t *testing.T) {
	wb := newFake(note("a", "# Fox Girl", 0, 0), note("b", "# Lantern", 300, 0), note("c", "# far", 0, 900))
	added, err := New(wb).AddGroup(ctx, contract.AddGroupInput{Name: "heroes", Holding: []string{"a", "b"}})
	if err != nil {
		t.Fatal(err)
	}
	g := wb.item(t, added.Id)
	if groupOf(wb.item(t, "a")) != g.Id || groupOf(wb.item(t, "b")) != g.Id || groupOf(wb.item(t, "c")) != "" {
		t.Fatal("membership does not follow the frame")
	}
	if wb.item(t, "a").X != 0 || g.X >= 0 || *g.Name != "heroes" {
		t.Fatalf("group %+v", g)
	}
}

func TestAnEmptyGroupIsPlacedBelowEverything(t *testing.T) {
	wb := newFake(note("a", "# Fox Girl", 0, 0))
	added, _ := New(wb).AddGroup(ctx, contract.AddGroupInput{Name: "later"})
	g := wb.item(t, added.Id)
	if g.Y <= 140 || g.W != emptyGroupW {
		t.Fatalf("%+v", g)
	}
	if groupOf(wb.item(t, "a")) != "" {
		t.Fatal("swallowed what was there")
	}
}

func TestEditingSendsOnlyTheText(t *testing.T) {
	wb := newFake(note("a", "# Fox Girl", 10, 20))
	if _, err := New(wb).EditNote(ctx, contract.EditNoteInput{Id: "a", Text: "# Vixen"}); err != nil {
		t.Fatal(err)
	}
	ops := wb.batches[0]
	if len(ops) != 1 || ops[0].Op != contract.BoardOpOpSet || len(ops[0].Fields) != 1 || ops[0].Fields["text"] != "# Vixen" {
		t.Fatalf("%+v", ops)
	}
	if got := wb.item(t, "a"); *got.Text != "# Vixen" || got.X != 10 {
		t.Fatalf("%+v", got)
	}
	wb.boards["1"].Items = append(wb.boards["1"].Items, group("g", "heroes", 0, 400, 300, 200))
	if _, err := New(wb).EditNote(ctx, contract.EditNoteInput{Id: "g", Text: "x"}); err == nil {
		t.Fatal("a group's text was edited")
	}
}

func TestARelationIsDrawnOnceEachWay(t *testing.T) {
	wb := newFake(note("a", "# Fox Girl", 0, 0), note("b", "# Lantern", 300, 0))
	added, err := New(wb).Relate(ctx, contract.RelateInput{From: "a", To: "b", Label: "rivals", Loose: ptr(true)})
	if err != nil {
		t.Fatal(err)
	}
	edges := wb.boards["1"].Edges
	if len(edges) != 1 || edges[0].Id != added.Id || edges[0].Label != "rivals" || edges[0].Loose == nil {
		t.Fatalf("%+v", edges)
	}
	if _, err := New(wb).Relate(ctx, contract.RelateInput{From: "a", To: "b", Label: "again"}); err == nil || !strings.Contains(err.Error(), added.Id) {
		t.Fatal(err)
	}
	if _, err := New(wb).Relate(ctx, contract.RelateInput{From: "b", To: "a", Label: "back"}); err != nil {
		t.Fatalf("the other way: %v", err)
	}
	if _, err := New(wb).Relate(ctx, contract.RelateInput{From: "a", To: "a", Label: "self"}); err == nil {
		t.Fatal("a thing related to itself")
	}
}

func TestMovingIntoAGroupPlacesThemInsideAndOutTakesThemOut(t *testing.T) {
	wb := newFake(group("g", "heroes", 0, 0, 300, 250), note("a", "# Fox Girl", 600, 0), note("b", "# Lantern", 900, 0))
	if _, err := New(wb).MoveIntoGroup(ctx, contract.MoveIntoGroupInput{Ids: []string{"a", "b"}, Group: ptr("g")}); err != nil {
		t.Fatal(err)
	}
	g := wb.item(t, "g")
	a, b := wb.item(t, "a"), wb.item(t, "b")
	if groupOf(a) != "g" || groupOf(b) != "g" || !centreIn(a, g) || !centreIn(b, g) {
		t.Fatalf("a %+v, b %+v, g %+v", a, b, g)
	}
	if place.Of(a) == place.Of(b) || a.Y == b.Y {
		t.Fatal("stacked on each other")
	}
	if _, err := New(wb).MoveIntoGroup(ctx, contract.MoveIntoGroupInput{Ids: []string{"a"}}); err != nil {
		t.Fatal(err)
	}
	a, g = wb.item(t, "a"), wb.item(t, "g")
	if groupOf(a) != "" || centreIn(a, g) {
		t.Fatalf("still in: %+v", a)
	}
}

func TestRemovingAGroupLeavesItsThingsOutOfItAndTakesRelationsByID(t *testing.T) {
	member := note("a", "# Fox Girl", 24, 44)
	member.Group = ptr("g")
	wb := newFake(group("g", "heroes", 0, 0, 300, 250), member, note("b", "# Lantern", 600, 0))
	wb.boards["1"].Edges = []contract.BoardEdge{{Id: "r1", From: "a", To: "b", Label: "rivals"}}
	if _, err := New(wb).Remove(ctx, contract.RemoveInput{Ids: []string{"g", "r1"}}); err != nil {
		t.Fatal(err)
	}
	if groupOf(wb.item(t, "a")) != "" || len(wb.boards["1"].Edges) != 0 || len(wb.boards["1"].Items) != 2 {
		t.Fatalf("%+v", wb.boards["1"])
	}
	if _, err := New(wb).Remove(ctx, contract.RemoveInput{Ids: []string{"zz"}}); err == nil {
		t.Fatal("removed what is not there")
	}
}

func TestABoardReadsAsTextWithItsIDs(t *testing.T) {
	member := note("a", "# Fox Girl\nquick, red", 24, 44)
	member.Group = ptr("g")
	swatch := contract.BoardItem{Id: "s", Kind: contract.BoardItemKindSwatch, X: 0, Y: 600, W: 120, H: 46,
		Colours: []string{"#c84b2c", "#222222"}, Names: []string{"coat", ""}}
	wb := newFake(group("g", "heroes", 0, 0, 300, 250), member, note("b", "# Lantern", 600, 0), swatch)
	wb.boards["1"].Edges = []contract.BoardEdge{{Id: "r1", From: "a", To: "b", Label: "rivals"}}
	read, err := New(wb).ReadBoard(ctx, contract.ReadBoardInput{})
	if err != nil {
		t.Fatal(err)
	}
	for _, want := range []string{
		`board 1 · "ideas" · 4 things, 1 relations · open in the workbench`,
		`group g "heroes"`,
		"  note a:\n      # Fox Girl\n      quick, red",
		"note b:\n    # Lantern",
		"swatch s: #c84b2c coat, #222222",
		"r1: a (Fox Girl) —rivals→ b (Lantern)",
	} {
		if !strings.Contains(read.Text, want) {
			t.Errorf("missing %q in:\n%s", want, read.Text)
		}
	}
	if read.Rev != 3 {
		t.Fatal(read.Rev)
	}
}

func TestANewBoardIsAnsweredByIdAndName(t *testing.T) {
	wb := newFake()
	made, err := New(wb).NewBoard(ctx, contract.NewBoardInput{Name: "the world"})
	if err != nil || made.Board != "2" || made.Name != "the world" {
		t.Fatalf("%+v, %v", made, err)
	}
}
