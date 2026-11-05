package tools

import (
	"context"
	"encoding/json"
	"strings"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

func TestViewPictureAnswersTheImageAndWhatItIs(t *testing.T) {
	done := call(t, connected(t, &fakeBoard{}), "view_picture", map[string]any{"id": "p1"})
	image, ok := done.Content[0].(*mcp.ImageContent)
	if done.IsError || !ok || string(image.Data) != "png!" || image.MIMEType != "image/png" {
		t.Fatalf("%+v", done.Content)
	}
	answer, _ := json.Marshal(done.StructuredContent)
	if !strings.Contains(string(answer), `"width":2`) {
		t.Fatalf("answer: %s", answer)
	}
}

func TestAPictureNeedsOneSourceAndADrawingAStroke(t *testing.T) {
	session := connected(t, &fakeBoard{})
	for name, refused := range map[string]struct {
		tool string
		args map[string]any
	}{
		"no source":   {"add_picture", map[string]any{"name": "lantern"}},
		"two sources": {"add_picture", map[string]any{"file": "a.png", "library_id": "x"}},
		"no strokes":  {"add_drawing", map[string]any{"strokes": []any{}}},
		"too small":   {"view_picture", map[string]any{"id": "p1", "size": 8}},
	} {
		done, err := session.CallTool(context.Background(), &mcp.CallToolParams{Name: refused.tool, Arguments: refused.args})
		if err == nil && !done.IsError {
			t.Errorf("%s: accepted", name)
		}
	}
	if done := call(t, session, "add_picture", map[string]any{"file": "J:/art/lantern.png"}); done.IsError {
		t.Fatalf("%+v", done.Content)
	}
	drawn := map[string]any{"strokes": []any{map[string]any{"pen": "pen", "colour": "#202020", "size": 4, "points": []float64{0, 0, 10, 10}}}}
	if done := call(t, session, "add_drawing", drawn); done.IsError {
		t.Fatalf("%+v", done.Content)
	}
}
