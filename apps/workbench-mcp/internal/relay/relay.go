// Package relay offers the workbench's agent tools to an MCP client: each tool is the one the
// workbench lists (GET /agent/tools), and each call is forwarded to it unchanged (POST
// /agent/tools/{name}). The tools are the workbench's (docs/spec/agent-tools.md); nothing here
// knows a board, so a tool added there reaches an agent without rebuilding this.
//
// When the workbench is not running at start, the tools are listed from tools.json, a copy of the
// workbench's list embedded at build (test.sh, `task mcp:tools`) less the tools only its chat is
// offered, so an agent still sees them; a call then says the workbench is not running. The list is
// asked for again every so often: a tool the workbench added is offered, one it no longer lists is
// taken away, and the client is told the list changed.
//
// A client may ask for some groups of tools only (Pick, from --tools): a tool is offered when it
// is in one of them.
package relay

import (
	"context"
	_ "embed"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"slices"
	"sort"
	"strings"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

//go:embed tools.json
var embedded []byte

// Tool is one tool as the workbench lists it. What else the workbench says of it (the words the
// page shows of a call) is not an agent's to read and is left out.
type Tool struct {
	Name         string               `json:"name"`
	Description  string               `json:"description"`
	InputSchema  json.RawMessage      `json:"inputSchema"`
	OutputSchema json.RawMessage      `json:"outputSchema"`
	Annotations  *mcp.ToolAnnotations `json:"annotations,omitempty"`
	// ChatOnly is a tool only the workbench's own chat is offered (web_search); the workbench
	// never lists it for an agent, so the embedded copy leaves it out too.
	ChatOnly bool `json:"chatOnly,omitempty"`
	// Groups are the sets the tool is in (board, catalog, tags, recipes, renders, sprites), which --tools picks
	// from. A workbench from before groups lists none, and its tools are offered whatever is
	// picked.
	Groups []string `json:"groups,omitempty"`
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
	own := agentsOwn(tools)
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

// Workbench is what the relay needs of the workbench (api.Client).
type Workbench interface {
	Tools(ctx context.Context) ([]Tool, error)
	Call(ctx context.Context, name string, args json.RawMessage) (Answer, error)
}

// Embedded answers the tools an agent was offered when this was built.
func Embedded() ([]Tool, error) {
	return forAgent(embedded)
}

// forAgent answers the tools of a copy of the workbench's agent_tools.json an agent is offered.
func forAgent(data []byte) ([]Tool, error) {
	var listed struct {
		Tools []Tool `json:"tools"`
	}
	if err := json.Unmarshal(data, &listed); err != nil {
		return nil, fmt.Errorf("tools.json: %w", err)
	}
	return agentsOwn(listed.Tools), nil
}

// agentsOwn answers tools less those only the workbench's chat is offered.
func agentsOwn(tools []Tool) []Tool {
	own := make([]Tool, 0, len(tools))
	for _, tool := range tools {
		if !tool.ChatOnly {
			own = append(own, tool)
		}
	}
	return own
}

// Register adds each tool to server, its calls forwarded to wb. A tool of a name already added is
// replaced. What a tool answers is not described: an agent reads the whole list before it starts,
// a third of it was that, and no call needs it.
func Register(server *mcp.Server, wb Workbench, tools []Tool) {
	for _, tool := range tools {
		server.AddTool(&mcp.Tool{
			Name:        tool.Name,
			Description: tool.Description,
			InputSchema: tool.InputSchema,
			Annotations: tool.Annotations,
		}, forward(wb, tool.Name))
	}
}

// Follow keeps server offering the workbench's tools, where it offers offered now: every so often
// it asks for them, and while the workbench answers, Sync makes the offered list its list. While
// it does not answer, the list stays as it is.
func Follow(ctx context.Context, server *mcp.Server, wb Workbench, offered []Tool, pick Pick, every time.Duration) {
	ticker := time.NewTicker(every)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			if tools, err := wb.Tools(ctx); err == nil {
				offered = Sync(server, wb, offered, pick.Offered(tools))
			}
		}
	}
}

// Sync makes server, which offers offered, offer tools instead: a tool no longer listed is
// removed, a new or changed one registered, and one unchanged left alone (so a client is told
// only of a real change). A tool only the workbench's chat is offered is never offered here, even
// should the workbench list it; tools not picked are left out before (Pick.Offered). It answers
// what is offered now.
func Sync(server *mcp.Server, wb Workbench, offered, tools []Tool) []Tool {
	tools = agentsOwn(tools)
	listed := make(map[string]bool, len(tools))
	for _, tool := range tools {
		listed[tool.Name] = true
	}
	was := make(map[string]Tool, len(offered))
	var gone []string
	for _, tool := range offered {
		was[tool.Name] = tool
		if !listed[tool.Name] {
			gone = append(gone, tool.Name)
		}
	}
	if len(gone) > 0 {
		server.RemoveTools(gone...)
	}
	var changed []Tool
	for _, tool := range tools {
		if old, ok := was[tool.Name]; !ok || !same(old, tool) {
			changed = append(changed, tool)
		}
	}
	Register(server, wb, changed)
	return tools
}

func same(a, b Tool) bool {
	left, errA := json.Marshal(a)
	right, errB := json.Marshal(b)
	return errA == nil && errB == nil && string(left) == string(right)
}

func forward(wb Workbench, name string) mcp.ToolHandler {
	return func(ctx context.Context, req *mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		args := json.RawMessage("{}")
		if len(req.Params.Arguments) > 0 && string(req.Params.Arguments) != "null" {
			args = req.Params.Arguments
		}
		answer, err := wb.Call(ctx, name, args)
		if err != nil {
			// A refusal is the tool's answer, said so a model can act on it, not a protocol error.
			return &mcp.CallToolResult{IsError: true, Content: []mcp.Content{&mcp.TextContent{Text: err.Error()}}}, nil
		}
		return Result(answer)
	}
}

// Result is a tool's answer as MCP carries it: the picture, if any, then the words a model reads
// (the result itself when the tool gave none), with the result as the structured content.
func Result(answer Answer) (*mcp.CallToolResult, error) {
	var content []mcp.Content
	if answer.Image != nil {
		data, err := base64.StdEncoding.DecodeString(answer.Image.Data)
		if err != nil {
			return nil, fmt.Errorf("the workbench answered a picture that is not base64: %w", err)
		}
		content = append(content, &mcp.ImageContent{Data: data, MIMEType: answer.Image.MIME})
	}
	switch {
	case answer.Text != nil:
		content = append(content, &mcp.TextContent{Text: *answer.Text})
	case answer.Image == nil:
		content = append(content, &mcp.TextContent{Text: string(answer.Result)})
	}
	return &mcp.CallToolResult{Content: content, StructuredContent: answer.Result}, nil
}
