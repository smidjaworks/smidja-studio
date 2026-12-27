// Package agenttools is the list of the workbench's agent tools as an agent from outside is offered
// them (GET /agent/tools), and what a call to one answers. The tools are the workbench's
// (docs/spec/agent-tools.md); nothing here knows one by name, so a tool added there reaches
// workbench-mcp and smidjactl without rebuilding either.
//
// A copy of the list is built in (tools.json, copied by test.sh and `task mcp:tools`), less the
// tools only the workbench's chat is offered, for when the workbench is not running.
package agenttools

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"slices"
	"sort"
	"strings"
)

//go:embed tools.json
var embedded []byte

// Tool is one tool as the workbench lists it. What else the workbench says of it (the words the
// page shows of a call) is not an agent's to read and is left out.
type Tool struct {
	Name         string          `json:"name"`
	Description  string          `json:"description"`
	InputSchema  json.RawMessage `json:"inputSchema"`
	OutputSchema json.RawMessage `json:"outputSchema"`
	Annotations  *Annotations    `json:"annotations,omitempty"`
	// ChatOnly is a tool only the workbench's own chat is offered (web_search); the workbench
	// never lists it for an agent, so the embedded copy leaves it out too.
	ChatOnly bool `json:"chatOnly,omitempty"`
	// Groups are the sets the tool is in (board, catalog, tags, recipes, renders, sprites), which
	// workbench-mcp's --tools picks from. A workbench from before groups lists none, and its tools
	// are offered whatever is picked.
	Groups []string `json:"groups,omitempty"`
	// Paths are the arguments that name a file or folder on this computer: smidjactl makes them
	// whole, since the workbench does not run in the terminal's folder.
	Paths []string `json:"paths,omitempty"`
	// Picture is a tool that answers a picture beside its result.
	Picture bool `json:"picture,omitempty"`
}

// Annotations is what a client is told of a tool, field for field the MCP SDK's ToolAnnotations,
// which the relay turns it into.
type Annotations struct {
	DestructiveHint *bool  `json:"destructiveHint,omitempty"`
	IdempotentHint  bool   `json:"idempotentHint"`
	OpenWorldHint   *bool  `json:"openWorldHint,omitempty"`
	ReadOnlyHint    bool   `json:"readOnlyHint"`
	Title           string `json:"title,omitempty"`
}

// Pick is the groups a client asked for; nil is every tool.
type Pick []string

// ParsePick reads --tools: groups apart by commas, each one of known. Empty is every tool.
func ParsePick(said string, known []string) (Pick, error) {
	var pick Pick
	for _, group := range strings.Split(said, ",") {
		group = strings.TrimSpace(group)
		if group == "" {
			continue
		}
		if !slices.Contains(known, group) {
			return nil, fmt.Errorf("--tools: there is no group %q; the groups are %s", group, strings.Join(known, ", "))
		}
		pick = append(pick, group)
	}
	return pick, nil
}

// Groups answers every group tools are in, sorted.
func Groups(tools []Tool) []string {
	var known []string
	for _, tool := range tools {
		for _, group := range tool.Groups {
			if !slices.Contains(known, group) {
				known = append(known, group)
			}
		}
	}
	sort.Strings(known)
	return known
}

// Known answers the groups --tools may name: those of the tools listed and those this was built
// with, so a group the running workbench is too old to have is waited for, not refused.
func Known(listed []Tool) ([]string, error) {
	built, err := Embedded()
	if err != nil {
		return nil, err
	}
	return Groups(append(built, listed...)), nil
}

// Offered answers the tools of tools an agent is offered under pick: none only the workbench's
// chat is offered, and, when groups were picked, those in one of them.
func (pick Pick) Offered(tools []Tool) []Tool {
	own := Own(tools)
	if pick == nil {
		return own
	}
	offered := make([]Tool, 0, len(own))
	for _, tool := range own {
		if len(tool.Groups) == 0 || slices.ContainsFunc(tool.Groups, func(g string) bool { return slices.Contains(pick, g) }) {
			offered = append(offered, tool)
		}
	}
	return offered
}

// Image is a picture a tool answered, base64.
type Image struct {
	Data string `json:"data"`
	MIME string `json:"mime"`
}

// Answer is what a tool answered: its result, and what a model reads beside it.
type Answer struct {
	Result json.RawMessage `json:"result"`
	Text   *string         `json:"text,omitempty"`
	Image  *Image          `json:"image,omitempty"`
}

// Embedded answers the tools an agent was offered when this was built.
func Embedded() ([]Tool, error) {
	return forAgent(embedded)
}

// Relay answers the tools workbench-mcp has of its own, which no workbench lists: the games, and
// which one its session works on. Their words are in the copy built in beside the workbench's.
func Relay() ([]Tool, error) {
	var listed struct {
		Relay []Tool `json:"relay"`
	}
	if err := json.Unmarshal(embedded, &listed); err != nil {
		return nil, fmt.Errorf("tools.json: %w", err)
	}
	return listed.Relay, nil
}

// forAgent answers the tools of a copy of the workbench's agent_tools.json an agent is offered.
func forAgent(data []byte) ([]Tool, error) {
	var listed struct {
		Tools []Tool `json:"tools"`
	}
	if err := json.Unmarshal(data, &listed); err != nil {
		return nil, fmt.Errorf("tools.json: %w", err)
	}
	return Own(listed.Tools), nil
}

// Own answers tools less those only the workbench's chat is offered.
func Own(tools []Tool) []Tool {
	own := make([]Tool, 0, len(tools))
	for _, tool := range tools {
		if !tool.ChatOnly {
			own = append(own, tool)
		}
	}
	return own
}
