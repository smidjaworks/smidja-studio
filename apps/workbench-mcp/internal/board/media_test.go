package board

import (
	"bytes"
	"image"
	"image/png"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
)

func pngFile(t *testing.T, w, h int) string {
	t.Helper()
	var out bytes.Buffer
	if err := png.Encode(&out, image.NewNRGBA(image.Rect(0, 0, w, h))); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(t.TempDir(), "lantern.png")
	if err := os.WriteFile(path, out.Bytes(), 0o644); err != nil {
		t.Fatal(err)
	}
	return path
}

func stroke(size float64, points ...float64) contract.BoardStroke {
	return contract.BoardStroke{Pen: contract.BoardStrokePenPen, Colour: "#202020", Size: size, Points: points}
}

func TestAPictureFromAFileIsUploadedAndFittedLikeThePageFitsOne(t *testing.T) {
	wb := newFake(note("a", "# Fox Girl", 0, 0))
	added, err := New(wb).AddPicture(ctx, contract.AddPictureInput{File: ptr(pngFile(t, 4, 2)), Near: ptr("a")})
	if err != nil {
		t.Fatal(err)
	}
	if len(wb.asked) != 1 || wb.asked[0].Upload == nil || wb.asked[0].Upload.Name != "lantern.png" {
		t.Fatalf("asked %+v", wb.asked)
	}
	got := wb.item(t, added.Id)
	if got.Kind != contract.BoardItemKindPicture || got.W != 240 || got.H != 120 || *got.Name != "lantern.png" || got.Source.Ref != "b1.png" {
		t.Fatalf("%+v", got)
	}
	if got.X < 220 {
		t.Fatalf("not beside a: %+v", got)
	}
}

func TestAPictureFromTheLibraryTakesTheNameAndSizeAsked(t *testing.T) {
	wb := newFake()
	added, err := New(wb).AddPicture(ctx, contract.AddPictureInput{LibraryId: ptr("e7"), Name: ptr("hero"), Size: ptr(1000)})
	if err != nil {
		t.Fatal(err)
	}
	got := wb.item(t, added.Id)
	if *wb.asked[0].LibraryId != "e7" || *got.Name != "hero" || got.W != 1000 || got.H != 500 {
		t.Fatalf("%+v", got)
	}
}

func TestAPictureNeedsExactlyOneSourceAndAPictureFile(t *testing.T) {
	service := New(newFake())
	for name, in := range map[string]contract.AddPictureInput{
		"none":    {},
		"two":     {LibraryId: ptr("e7"), RenderId: ptr("r1")},
		"not one": {File: ptr("notes.txt")},
		"missing": {File: ptr(filepath.Join(t.TempDir(), "gone.png"))},
	} {
		if _, err := service.AddPicture(ctx, in); err == nil {
			t.Errorf("%s: accepted", name)
		}
	}
}

func TestADrawingIsMovedToItsCornerWithRoomForThePen(t *testing.T) {
	wb := newFake()
	added, err := New(wb).AddDrawing(ctx, contract.AddDrawingInput{Strokes: []contract.BoardStroke{stroke(6, 100, 50, 300.04, 150)}})
	if err != nil {
		t.Fatal(err)
	}
	got := wb.item(t, added.Id)
	// A margin of 3 + 2 round a 200×100 box.
	if got.Kind != contract.BoardItemKindInk || *got.Vw < 210 || *got.Vw > 210.1 || *got.Vh != 110 || got.W != 210 || got.H != 110 {
		t.Fatalf("%+v %v %v", got, *got.Vw, *got.Vh)
	}
	if p := got.Strokes[0].Points; p[0] != 5 || p[1] != 5 || p[2] != 205 || p[3] != 105 {
		t.Fatalf("points %v", p)
	}
}

func TestALargeDrawingIsShrunkAndOddPointsAreRefused(t *testing.T) {
	wb := newFake()
	added, err := New(wb).AddDrawing(ctx, contract.AddDrawingInput{Strokes: []contract.BoardStroke{stroke(2, 0, 0, 2000, 1000)}})
	if err != nil {
		t.Fatal(err)
	}
	if got := wb.item(t, added.Id); got.W != 480 || got.H < 240 || got.H > 242 {
		t.Fatalf("%+v", got)
	}
	if _, err := New(wb).AddDrawing(ctx, contract.AddDrawingInput{Strokes: []contract.BoardStroke{stroke(2, 1, 2, 3)}}); err == nil {
		t.Fatal("odd points accepted")
	}
}

func TestWhatTheWorkbenchLeftOutIsAnError(t *testing.T) {
	wb := newFake()
	wb.leaveOut = true
	_, err := New(wb).AddDrawing(ctx, contract.AddDrawingInput{Strokes: []contract.BoardStroke{stroke(2, 0, 0, 10, 10)}})
	if err == nil || !strings.Contains(err.Error(), "did not keep") {
		t.Fatalf("%v", err)
	}
}

func TestAPictureIsViewedShrunkToTheSizeAsked(t *testing.T) {
	data, _ := os.ReadFile(pngFile(t, 2000, 1000))
	pic := contract.BoardItem{Id: "p", Kind: contract.BoardItemKindPicture, W: 240, H: 120, Name: ptr("lantern"),
		Source: &contract.BoardSource{Kind: contract.BoardSourceKindBoard, Ref: "b1.png"}}
	wb := newFake(pic, note("a", "# Fox Girl", 0, 400))
	wb.file = data
	seen, fitted, err := New(wb).ViewPicture(ctx, contract.ViewPictureInput{Id: "p", Size: ptr(500)})
	if err != nil {
		t.Fatal(err)
	}
	if seen.Width != 500 || seen.Height != 250 || fitted.MIME != "image/png" || seen.Name != "lantern" {
		t.Fatalf("%+v", seen)
	}
	if _, _, err := New(wb).ViewPicture(ctx, contract.ViewPictureInput{Id: "a"}); err == nil || !strings.Contains(err.Error(), "not a picture") {
		t.Fatalf("a note viewed: %v", err)
	}
}
