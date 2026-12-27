package relay

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"slices"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/api"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/find"
)

// Games is which game a session's calls go to (find.Session).
type Games interface {
	List(ctx context.Context) (find.Games, error)
	Choose(ctx context.Context, game string) (find.Listed, error)
	// Lost is what there is to do once the session's game has gone.
	Lost() string
}

// RegisterGames adds the relay's own tools to server: the games listed, and one chosen. The
// workbench's tools each act in one game, so which one that is belongs here; the two are offered
// whatever groups are picked. tools is their words (agenttools.Relay).
func RegisterGames(server *mcp.Server, games Games, tools []agenttools.Tool) error {
	does := map[string]func(context.Context, json.RawMessage) (agenttools.Answer, error){
		"list_games": func(ctx context.Context, _ json.RawMessage) (agenttools.Answer, error) {
			return listGames(ctx, games)
		},
		"choose_game": func(ctx context.Context, args json.RawMessage) (agenttools.Answer, error) {
			return chooseGame(ctx, games, args)
		},
	}
	for _, tool := range tools {
		do, isKnown := does[tool.Name]
		if !isKnown {
			return fmt.Errorf("tools.json: workbench-mcp has no tool %s of its own", tool.Name)
		}
		delete(does, tool.Name)
		add(server, tool, do)
	}
	for name := range does {
		return fmt.Errorf("tools.json does not describe %s: run `task gen`, then build again", name)
	}
	return nil
}

func listGames(ctx context.Context, games Games) (agenttools.Answer, error) {
	listed, err := games.List(ctx)
	if err != nil {
		return agenttools.Answer{}, err
	}
	text := listed.Lines("this session works on it", "the next call takes it")
	if len(listed.Games) == 0 {
		text = "the workbench has no games yet"
	}
	isListed := slices.ContainsFunc(listed.Games, func(g find.Listed) bool { return g.ID == listed.WorksOn })
	switch {
	case listed.WorksOn != "" && !isListed:
		text += "\nthis session works on " + listed.WorksOn + ", which is not in the list"
	case listed.WorksOn == "" && listed.WouldTake == "":
		text += "\nthis session works on none yet: choose one with choose_game"
	}
	if listed.FixedBy != "" {
		text += "\nworkbench-mcp was started for that game alone (" + listed.FixedBy + ")"
	}
	return answer(listed, text)
}

func chooseGame(ctx context.Context, games Games, args json.RawMessage) (agenttools.Answer, error) {
	var asked struct {
		Game string `json:"game"`
	}
	read := json.NewDecoder(bytes.NewReader(args))
	read.DisallowUnknownFields()
	if err := read.Decode(&asked); err != nil || asked.Game == "" {
		return agenttools.Answer{}, errors.New("choose_game takes `game` alone: a game's id or its name, as list_games says them")
	}
	game, err := games.Choose(ctx, asked.Game)
	if err != nil {
		return agenttools.Answer{}, err
	}
	return answer(game, "every call of this session goes to "+game.Said()+" from now on")
}

func answer(result any, text string) (agenttools.Answer, error) {
	data, err := json.Marshal(result)
	return agenttools.Answer{Result: data, Text: &text}, err
}

// The codes the workbench refuses with a call to a game that has gone: taken off its list, or its
// folder moved.
var gameGone = []string{"project.missing", "project.folder_gone"}

// InGame is wb for a session on one of games: a refusal since that game has gone says so, and what
// there is to do about it.
func InGame(wb Workbench, games Games) Workbench { return inGame{wb, games} }

type inGame struct {
	Workbench
	games Games
}

func (g inGame) Call(ctx context.Context, name string, args json.RawMessage) (agenttools.Answer, error) {
	answer, err := g.Workbench.Call(ctx, name, args)
	var refused *api.Refusal
	if errors.As(err, &refused) && slices.Contains(gameGone, refused.Code) {
		return answer, fmt.Errorf("%w; %s", err, g.games.Lost())
	}
	return answer, err
}
