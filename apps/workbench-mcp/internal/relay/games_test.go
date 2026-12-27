package relay

import (
	"context"
	"encoding/json"
	"errors"
	"strings"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/api"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/find"
)

// games is a session's games from a table.
type games struct {
	listed find.Games
	chosen string
}

func (g *games) List(context.Context) (find.Games, error) { return g.listed, nil }

func (g *games) Choose(_ context.Context, said string) (find.Listed, error) {
	if said == "Owl" {
		return find.Listed{}, errors.New("several games are called Owl")
	}
	g.chosen = said
	return find.Listed{ID: said, Name: "Fox girl"}, nil
}

func (g *games) Lost() string { return "choose_game takes another" }

// ownTools is a session with a server that has the relay's own tools and no other.
func ownTools(t *testing.T, g Games) *mcp.ClientSession {
	t.Helper()
	own, err := agenttools.Relay()
	if err != nil {
		t.Fatal(err)
	}
	server := mcp.NewServer(&mcp.Implementation{Name: "relay", Version: "test"}, nil)
	if err := RegisterGames(server, g, own); err != nil {
		t.Fatal(err)
	}
	return connected(t, server)
}

func asked(t *testing.T, s *mcp.ClientSession, name string, args map[string]any) (text string, isRefused bool) {
	t.Helper()
	done, err := s.CallTool(context.Background(), &mcp.CallToolParams{Name: name, Arguments: args})
	if err != nil {
		t.Fatal(err)
	}
	return done.Content[0].(*mcp.TextContent).Text, done.IsError
}

func TestTheRelaysOwnToolsSayTrulyWhatTheyChange(t *testing.T) {
	listed, err := ownTools(t, &games{}).ListTools(context.Background(), nil)
	if err != nil || len(listed.Tools) != 2 {
		t.Fatalf("%+v, %v", listed, err)
	}
	for _, tool := range listed.Tools {
		hints := tool.Annotations
		if tool.Description == "" || hints.ReadOnlyHint != (tool.Name == "list_games") || *hints.DestructiveHint {
			t.Errorf("%s: %+v", tool.Name, hints)
		}
	}
}

func TestTheGamesAreListedWithTheOneTheSessionWorksOn(t *testing.T) {
	open := true
	fox, owl := find.Listed{ID: "fox", Name: "Fox girl", InWindow: &open}, find.Listed{ID: "owl", Name: "Owl"}
	both := []find.Listed{fox, owl}
	for want, listed := range map[string]find.Games{
		"fox \"Fox girl\", open in a window\nowl \"Owl\", this session works on it":                                                {Games: both, WorksOn: "owl"},
		"fox \"Fox girl\", open in a window, the next call takes it\nowl \"Owl\"":                                                  {Games: both, WouldTake: "fox"},
		"owl \"Owl\"\nthis session works on none yet: choose one with choose_game":                                                 {Games: []find.Listed{owl}},
		"owl \"Owl\"\nthis session works on cli, which is not in the list\nworkbench-mcp was started for that game alone (--game)": {Games: []find.Listed{owl}, WorksOn: "cli", FixedBy: "--game"},
	} {
		if text, isRefused := asked(t, ownTools(t, &games{listed: listed}), "list_games", nil); isRefused || text != want {
			t.Errorf("%q, not %q", text, want)
		}
	}
}

func TestAGameIsChosenAndARefusalIsTheToolsAnswer(t *testing.T) {
	g := &games{}
	s := ownTools(t, g)
	if text, isRefused := asked(t, s, "choose_game", map[string]any{"game": "fox"}); isRefused || g.chosen != "fox" || !strings.Contains(text, "fox (Fox girl)") {
		t.Fatalf("%q, chosen %q", text, g.chosen)
	}
	for _, args := range []map[string]any{{"game": "Owl"}, {}, {"game": ""}, {"game": "fox", "board": "1"}} {
		if text, isRefused := asked(t, s, "choose_game", args); !isRefused {
			t.Errorf("%v: %q", args, text)
		}
	}
}

// refusing is a workbench that refuses every call.
type refusing struct {
	fake
	with error
}

func (r *refusing) Call(context.Context, string, json.RawMessage) (agenttools.Answer, error) {
	return agenttools.Answer{}, r.with
}

func TestAGameThatHasGoneIsSaidWithWhatThereIsToDo(t *testing.T) {
	for code, isGone := range map[string]bool{"project.missing": true, "project.folder_gone": true, "board.missing": false} {
		refused := &api.Refusal{Status: 404, Code: code, Message: "no"}
		_, err := InGame(&refusing{with: refused}, &games{}).Call(context.Background(), "list_boards", nil)
		if !errors.Is(err, refused) || strings.Contains(err.Error(), "choose_game takes another") != isGone {
			t.Errorf("%s: %v", code, err)
		}
	}
}
