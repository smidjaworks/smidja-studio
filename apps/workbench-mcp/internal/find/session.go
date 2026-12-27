package find

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"time"
)

// How a game is named where none could be taken, said at the end of the refusal: ByFlag to a
// person in a terminal, ByTool to an agent, which cannot start its server again.
const (
	ByFlag = "name one with --game <id> (or WORKBENCH_GAME)"
	ByTool = "choose one with choose_game, which takes any game list_games lists (or start workbench-mcp with --game <id>)"
)

// listWait is how long the workbench may take to say its games: it looks for each one's folder.
const listWait = 15 * time.Second

// Session is the game one agent's calls go to, or one command's. The workbench is found again for
// every call, as one started again on another port is, but the game stays the one the first call
// was for, whatever window the person opens or switches to meanwhile, until another is chosen.
type Session struct {
	url string
	how string // ByFlag or ByTool
	// fixed is the game named from the start and what named it; no other can be chosen then.
	fixed, fixedBy string

	mu   sync.Mutex // an agent's calls come at once
	kept string     // the game of the first call, or the one chosen; "" until then
}

// NewSession is a session with the workbench at the address url (Base's, "" for none given), on
// the game named (--game, "" for none). how is ByFlag or ByTool.
func NewSession(url, game, how string) *Session {
	s := &Session{url: url, how: how}
	s.fixed, s.fixedBy = namedAtStart(url, game)
	return s
}

// namedAtStart is the game a session was started on and what named it, "" when nothing did:
// --game, the address given (a game's page), WORKBENCH_GAME, then the address in WORKBENCH_URL.
func namedAtStart(url, game string) (id, by string) {
	_, ofURL, _ := address(url)
	_, ofKept, _ := address(os.Getenv("WORKBENCH_URL"))
	switch kept := os.Getenv("WORKBENCH_GAME"); {
	case game != "":
		return game, "--game"
	case ofURL != "":
		return ofURL, "the address in --url"
	case kept != "":
		return kept, "WORKBENCH_GAME"
	case url == "" && ofKept != "":
		return ofKept, "the address in WORKBENCH_URL"
	}
	return "", ""
}

// At is the address of the game a call goes to: the workbench's, and in it the session's game.
func (s *Session) At(ctx context.Context) (string, error) {
	base, err := Base(ctx, s.url)
	if err != nil {
		return "", err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.game() == "" {
		if s.kept, err = s.open(ctx, base); err != nil {
			return "", err
		}
	}
	return Scoped(base, s.game()), nil
}

// game is the session's game, "" while it has none. Asked with mu held.
func (s *Session) game() string {
	if s.fixed != "" {
		return s.fixed
	}
	return s.kept
}

// open is the one game the desktop app shows in a window. Several are refused, named; none (or an
// app that keeps no windows.json) is ErrNoGame. A workbench given by its address, with no game, is
// ErrUnnamed.
func (s *Session) open(ctx context.Context, base string) (string, error) {
	if !s.byLock() {
		return "", fmt.Errorf("%w: %s", ErrUnnamed, s.how)
	}
	games, _ := s.inWindows()
	switch len(games) {
	case 1:
		return games[0], nil
	case 0:
		return "", fmt.Errorf("%w: open one, or %s", ErrNoGame, s.how)
	}
	return "", fmt.Errorf("several games are open in Smidja Studio windows (%s): %s", named(ctx, base, games), s.how)
}

// byLock is whether the workbench is the desktop app, found by its lock: windows.json is its own.
func (s *Session) byLock() bool { return s.url == "" && os.Getenv("WORKBENCH_URL") == "" }

// inWindows is the games the desktop app shows in a window, and whether that is known.
func (s *Session) inWindows() ([]string, bool) {
	home, err := Home()
	if err != nil || !s.byLock() {
		return nil, false
	}
	return shown(filepath.Join(home, WindowsFile))
}

// Listed is a game the workbench lists.
type Listed struct {
	ID   string `json:"id"`
	Name string `json:"name,omitempty"`
	// InWindow is whether a window of the desktop app shows it, nil when that is not known.
	InWindow *bool `json:"in_window,omitempty"`
	// Gone is a game whose folder is not where it was; no call can go to it.
	Gone bool `json:"gone,omitempty"`
}

// Said is the game as a sentence names it: "id (its name)".
func (l Listed) Said() string {
	if l.Name == "" {
		return l.ID
	}
	return l.ID + " (" + l.Name + ")"
}

// Games is the workbench's games, and which one a session works on.
type Games struct {
	Games []Listed `json:"games"`
	// WorksOn is the session's game, "" while it has none. It may be one the list has not: a
	// folder opened on the command line, or a game taken off the list since.
	WorksOn string `json:"works_on,omitempty"`
	// FixedBy is what named it from the start, so that no other can be chosen.
	FixedBy string `json:"fixed_by,omitempty"`
	// WouldTake is the game the next call takes while there is none: the one open in a window.
	WouldTake string `json:"would_take,omitempty"`
}

// List answers the games. Reading them settles nothing: a session with no game still has none.
func (s *Session) List(ctx context.Context) (Games, error) {
	ctx, cancel := context.WithTimeout(ctx, listWait)
	defer cancel()
	base, err := Base(ctx, s.url)
	if err != nil {
		return Games{}, err
	}
	games, err := listed(ctx, base)
	if err != nil {
		return Games{}, err
	}
	open, isKnown := s.inWindows()
	for i := range games {
		if isKnown {
			isOpen := slices.Contains(open, games[i].ID)
			games[i].InWindow = &isOpen
		}
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	answer := Games{Games: games, WorksOn: s.game(), FixedBy: s.fixedBy}
	if answer.WorksOn == "" && len(open) == 1 {
		answer.WouldTake = open[0]
	}
	return answer, nil
}

// Lines is the games as they are read, one a line; the session's game is said to be so with
// worksOn, the one the next call takes with wouldTake.
func (g Games) Lines(worksOn, wouldTake string) string {
	lines := make([]string, len(g.Games))
	for i, game := range g.Games {
		said := fmt.Sprintf("%s %q", game.ID, game.Name)
		if game.InWindow != nil && *game.InWindow {
			said += ", open in a window"
		}
		if game.Gone {
			said += ", its folder is not where it was"
		}
		switch game.ID {
		case g.WorksOn:
			said += ", " + worksOn
		case g.WouldTake:
			said += ", " + wouldTake
		}
		lines[i] = said
	}
	return strings.Join(lines, "\n")
}

// Choose makes the game said, by its id or its name, the one every later call goes to.
func (s *Session) Choose(ctx context.Context, said string) (Listed, error) {
	games, err := s.List(ctx)
	var game Listed
	if err == nil {
		game, err = games.find(said)
	}
	if err != nil && s.fixed != "" && said == s.fixed {
		return Listed{ID: said}, nil // a folder opened on the command line is in no list
	}
	if s.fixed != "" && (err != nil || game.ID != s.fixed) {
		return Listed{}, fmt.Errorf("workbench-mcp was started for the game %s alone (%s), so no other can be chosen; whoever started it can leave that out", s.fixed, s.fixedBy)
	}
	if err != nil {
		return Listed{}, err
	}
	if game.Gone {
		return Listed{}, fmt.Errorf("the folder of %s is not where it was: the person opens the game in Smidja Studio, which asks where it is now", game.Said())
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.kept = game.ID
	return game, nil
}

// find is the game said names: by its id, else by its name in any case. A name several have is
// refused with their ids.
func (g Games) find(said string) (Listed, error) {
	wanted := strings.Join(strings.Fields(said), " ")
	var called []Listed
	for _, game := range g.Games {
		if game.ID == said {
			return game, nil
		}
		if strings.EqualFold(strings.Join(strings.Fields(game.Name), " "), wanted) {
			called = append(called, game)
		}
	}
	switch {
	case len(called) == 1:
		return called[0], nil
	case len(called) > 1:
		return Listed{}, fmt.Errorf("several games are called %s; choose one by its id: %s", wanted, ids(called))
	case len(g.Games) == 0:
		return Listed{}, errors.New("the workbench has no games yet: the person starts one in Smidja Studio")
	}
	return Listed{}, fmt.Errorf("there is no game %q; there is %s", said, ids(g.Games))
}

// ids is each game by its id and name.
func ids(games []Listed) string {
	said := make([]string, len(games))
	for i, game := range games {
		said[i] = game.Said()
	}
	return strings.Join(said, ", ")
}

// Lost is what there is to do about a session's game that has gone, said after the refusal.
func (s *Session) Lost() string {
	if s.fixed != "" {
		return fmt.Sprintf("the game workbench-mcp was started for (%s) has gone, so it has to be started again for another", s.fixedBy)
	}
	return "the game this session works on has gone: list_games lists the ones there are, and choose_game takes another"
}
