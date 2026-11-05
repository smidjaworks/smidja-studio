package tools

import (
	"context"
	"encoding/json"
	"errors"
	"strings"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/picture"
)

// fakeBoard answers every tool, keeping the add_note calls it was handed.
type fakeBoard struct{ notes []contract.AddNoteInput }

func (b *fakeBoard) ListBoards(context.Context, contract.ListBoardsInput) (contract.BoardsAnswer, error) {
	return contract.BoardsAnswer{Active: "1", Boards: []contract.BoardRow{{Id: "1", Name: "ideas"}}}, nil
}
func (b *fakeBoard) ReadBoard(context.Context, contract.ReadBoardInput) (contract.BoardText, error) {
	return contract.BoardText{Board: "1", Rev: 2, Text: "board 1 · \"ideas\""}, nil
}
func (b *fakeBoard) NewBoard(context.Context, contract.NewBoardInput) (contract.NewBoardAnswer, error) {
	return contract.NewBoardAnswer{}, errors.New("no game is open (project.none)")
}
func (b *fakeBoard) AddNote(_ context.Context, in contract.AddNoteInput) (contract.Added, error) {
	b.notes = append(b.notes, in)
	return contract.Added{Board: "1", Id: "n1", Rev: 7}, nil
}
func (b *fakeBoard) AddSwatch(context.Context, contract.AddSwatchInput) (contract.Added, error) {
	return contract.Added{}, nil
}
func (b *fakeBoard) AddPicture(context.Context, contract.AddPictureInput) (contract.Added, error) {
	return contract.Added{Board: "1", Id: "p1", Rev: 8}, nil
}
func (b *fakeBoard) AddDrawing(context.Context, contract.AddDrawingInput) (contract.Added, error) {
	return contract.Added{Board: "1", Id: "d1", Rev: 9}, nil
}
func (b *fakeBoard) ViewPicture(context.Context, contract.ViewPictureInput) (contract.PictureSeen, picture.Fitted, error) {
	return contract.PictureSeen{Board: "1", Id: "p1", Name: "lantern", Width: 2, Height: 1},
		picture.Fitted{Data: []byte("png!"), MIME: "image/png", Width: 2, Height: 1}, nil
}
func (b *fakeBoard) AddGroup(context.Context, contract.AddGroupInput) (contract.Added, error) {
	return contract.Added{}, nil
}
func (b *fakeBoard) EditNote(context.Context, contract.EditNoteInput) (contract.Changed, error) {
	return contract.Changed{}, nil
}
func (b *fakeBoard) Relate(context.Context, contract.RelateInput) (contract.Added, error) {
	return contract.Added{}, nil
}
func (b *fakeBoard) MoveIntoGroup(context.Context, contract.MoveIntoGroupInput) (contract.Changed, error) {
	return contract.Changed{}, nil
}
func (b *fakeBoard) Remove(context.Context, contract.RemoveInput) (contract.Changed, error) {
	return contract.Changed{}, nil
}

// connected is a client session talking to a server with the tools, over in-memory pipes.
func connected(t *testing.T, board Board) *mcp.ClientSession {
	t.Helper()
	ctx := context.Background()
	server := mcp.NewServer(&mcp.Implementation{Name: "workbench-mcp", Version: "test"}, nil)
	Register(server, board)
	serverSide, clientSide := mcp.NewInMemoryTransports()
	if _, err := server.Connect(ctx, serverSide, nil); err != nil {
		t.Fatal(err)
	}
	client := mcp.NewClient(&mcp.Implementation{Name: "test", Version: "test"}, nil)
	session, err := client.Connect(ctx, clientSide, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { session.Close() })
	return session
}

func call(t *testing.T, session *mcp.ClientSession, name string, args map[string]any) *mcp.CallToolResult {
	t.Helper()
	done, err := session.CallTool(context.Background(), &mcp.CallToolParams{Name: name, Arguments: args})
	if err != nil {
		t.Fatalf("%s: %v", name, err)
	}
	return done
}

func TestEveryToolOfTheContractIsOfferedAsItDescribesIt(t *testing.T) {
	session := connected(t, &fakeBoard{})
	listed, err := session.ListTools(context.Background(), nil)
	if err != nil {
		t.Fatal(err)
	}
	described, _ := contract.Tools()
	if len(listed.Tools) != len(described) {
		t.Fatalf("offered %d tools, the contract has %d", len(listed.Tools), len(described))
	}
	offered := map[string]*mcp.Tool{}
	for _, tool := range listed.Tools {
		offered[tool.Name] = tool
	}
	for _, want := range described {
		got, ok := offered[want.Name]
		if !ok {
			t.Errorf("%s is not offered", want.Name)
			continue
		}
		if got.Description != want.Description {
			t.Errorf("%s: description %q", want.Name, got.Description)
		}
		var wantSchema, gotSchema any
		json.Unmarshal(want.InputSchema, &wantSchema)
		data, _ := json.Marshal(got.InputSchema)
		json.Unmarshal(data, &gotSchema)
		a, _ := json.Marshal(wantSchema)
		b, _ := json.Marshal(gotSchema)
		if string(a) != string(b) {
			t.Errorf("%s: offered\n%s\nnot\n%s", want.Name, b, a)
		}
	}
}

func TestTheSchemaCarriesTheAPIsLimits(t *testing.T) {
	var schema struct {
		Properties map[string]struct {
			MaxLength int    `json:"maxLength"`
			Pattern   string `json:"pattern"`
		} `json:"properties"`
	}
	json.Unmarshal(contract.Named("add_note").InputSchema, &schema)
	if schema.Properties["text"].MaxLength != 20000 || schema.Properties["near"].Pattern == "" || schema.Properties["board"].Pattern == "" {
		t.Fatalf("%+v", schema)
	}
}

func TestACallIsHandedOverTypedAndAnsweredStructured(t *testing.T) {
	board := &fakeBoard{}
	session := connected(t, board)
	done := call(t, session, "add_note", map[string]any{"text": "# Fox Girl\nquick, red", "near": "a1"})
	if done.IsError {
		t.Fatalf("refused: %+v", done.Content)
	}
	if len(board.notes) != 1 || board.notes[0].Text != "# Fox Girl\nquick, red" || *board.notes[0].Near != "a1" {
		t.Fatalf("handed over: %+v", board.notes)
	}
	answer, _ := json.Marshal(done.StructuredContent)
	if !strings.Contains(string(answer), `"id":"n1"`) {
		t.Fatalf("answer: %s", answer)
	}
}

func TestReadBoardAnswersTheBoardAsText(t *testing.T) {
	done := call(t, connected(t, &fakeBoard{}), "read_board", map[string]any{})
	text, ok := done.Content[0].(*mcp.TextContent)
	if !ok || !strings.HasPrefix(text.Text, "board 1") {
		t.Fatalf("%+v", done.Content)
	}
}

func TestAWorkbenchRefusalIsTheToolsErrorText(t *testing.T) {
	done := call(t, connected(t, &fakeBoard{}), "new_board", map[string]any{"name": "the world"})
	text, _ := done.Content[0].(*mcp.TextContent)
	if !done.IsError || text == nil || !strings.Contains(text.Text, "project.none") {
		t.Fatalf("%+v", done)
	}
}

func TestACallTheSchemaRefusesNeverReachesTheBoard(t *testing.T) {
	board := &fakeBoard{}
	session := connected(t, board)
	for name, args := range map[string]map[string]any{
		"too long":   {"text": strings.Repeat("x", 20001)},
		"bad id":     {"text": "# Note", "near": "not an id!"},
		"bad board":  {"text": "# Note", "board": "ideas"},
		"no text":    {"page": true},
		"unexpected": {"text": "# Note", "x": 10},
	} {
		if done := call(t, session, "add_note", args); !done.IsError {
			t.Errorf("%s: accepted", name)
		}
	}
	if done := call(t, session, "add_swatch", map[string]any{"colours": []string{"red"}}); !done.IsError {
		t.Error("a colour that is not #rrggbb: accepted")
	}
	if len(board.notes) != 0 {
		t.Fatalf("reached the board: %+v", board.notes)
	}
}
