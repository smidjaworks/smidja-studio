package tools

import (
	"context"
	"encoding/json"
	"strings"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
)

// fakeBoard answers add_note with a fixed id and keeps what it was given.
type fakeBoard struct{ got []contract.AddNoteInput }

func (b *fakeBoard) AddNote(_ context.Context, in contract.AddNoteInput) (contract.AddNoteOutput, error) {
	b.got = append(b.got, in)
	return contract.AddNoteOutput{Board: "1", Id: "n1", Rev: 7}, nil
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

func TestAModelIsOfferedTheToolAsTheSchemaDescribesIt(t *testing.T) {
	session := connected(t, &fakeBoard{})
	listed, err := session.ListTools(context.Background(), nil)
	if err != nil {
		t.Fatal(err)
	}
	if len(listed.Tools) != 1 || listed.Tools[0].Name != "add_note" {
		t.Fatalf("tools: %+v", listed.Tools)
	}
	offered, _ := json.Marshal(listed.Tools[0].InputSchema)
	var schema struct {
		Properties map[string]struct {
			MaxLength int    `json:"maxLength"`
			Pattern   string `json:"pattern"`
		} `json:"properties"`
		Required []string `json:"required"`
	}
	if err := json.Unmarshal(offered, &schema); err != nil {
		t.Fatal(err)
	}
	// The note's limit and the id pattern are workbench-api's, reached through the $refs.
	if schema.Properties["text"].MaxLength != 20000 || schema.Properties["near"].Pattern == "" {
		t.Fatalf("schema offered: %s", offered)
	}
	if !strings.Contains(listed.Tools[0].Description, "# Title") {
		t.Fatalf("description: %q", listed.Tools[0].Description)
	}
}

func TestACallIsHandedOverTypedAndAnsweredStructured(t *testing.T) {
	board := &fakeBoard{}
	session := connected(t, board)
	done, err := session.CallTool(context.Background(), &mcp.CallToolParams{
		Name:      "add_note",
		Arguments: map[string]any{"text": "# Fox Girl\nquick, red", "near": "a1"},
	})
	if err != nil {
		t.Fatal(err)
	}
	if done.IsError {
		t.Fatalf("refused: %+v", done.Content)
	}
	if len(board.got) != 1 || board.got[0].Text != "# Fox Girl\nquick, red" || *board.got[0].Near != "a1" {
		t.Fatalf("handed over: %+v", board.got)
	}
	answer, _ := json.Marshal(done.StructuredContent)
	if !strings.Contains(string(answer), `"id":"n1"`) {
		t.Fatalf("answer: %s", answer)
	}
}

func TestACallTheSchemaRefusesNeverReachesTheBoard(t *testing.T) {
	board := &fakeBoard{}
	session := connected(t, board)
	for name, args := range map[string]map[string]any{
		"too long":   {"text": strings.Repeat("x", 20001)},
		"bad id":     {"text": "# Note", "near": "not an id!"},
		"no text":    {"page": true},
		"unexpected": {"text": "# Note", "x": 10},
	} {
		done, err := session.CallTool(context.Background(), &mcp.CallToolParams{Name: "add_note", Arguments: args})
		if err != nil {
			t.Fatalf("%s: %v", name, err)
		}
		if !done.IsError {
			t.Errorf("%s: accepted", name)
		}
	}
	if len(board.got) != 0 {
		t.Fatalf("reached the board: %+v", board.got)
	}
}
