// Package relay offers the workbench's agent tools to an MCP client: each tool is the one the
// workbench lists (GET /agent/tools), and each call is forwarded to it unchanged (POST
// /agent/tools/{name}). The tools are the workbench's (docs/spec/agent-tools.md); nothing here
// knows a board, so a tool added there reaches an agent without rebuilding this.
//
// When the workbench is not running at start, the tools are listed from the copy built in
// (agenttools.Embedded), so an agent still sees them; a call then says the workbench is not
// running. The list is asked for again every so often: a tool the workbench added is offered, one
// it no longer lists is taken away, and the client is told the list changed.
//
// A client may ask for some groups of tools only (agenttools.Pick, from --tools): a tool is
// offered when it is in one of them.
//
// Two tools are the relay's own (games.go): which games there are, and which one the session's
// calls go to. The workbench is never asked for them.
package relay

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
)

// Workbench is what the relay needs of the workbench (api.Client).
type Workbench interface {
	Tools(ctx context.Context) ([]agenttools.Tool, error)
	Call(ctx context.Context, name string, args json.RawMessage) (agenttools.Answer, error)
}

// Register adds each tool to server, its calls forwarded to wb. A tool of a name already added is
// replaced. What a tool answers is not described: an agent reads the whole list before it starts,
// a third of it was that, and no call needs it.
func Register(server *mcp.Server, wb Workbench, tools []agenttools.Tool) {
	for _, tool := range tools {
		add(server, tool, func(ctx context.Context, args json.RawMessage) (agenttools.Answer, error) {
			return wb.Call(ctx, tool.Name, args)
		})
	}
}

func add(server *mcp.Server, tool agenttools.Tool, do func(context.Context, json.RawMessage) (agenttools.Answer, error)) {
	server.AddTool(&mcp.Tool{
		Name:        tool.Name,
		Description: tool.Description,
		InputSchema: tool.InputSchema,
		Annotations: (*mcp.ToolAnnotations)(tool.Annotations),
	}, handler(do))
}

// Follow keeps server offering the workbench's tools, where it offers offered now: every so often
// it asks for them, and while the workbench answers, Sync makes the offered list its list. While
// it does not answer, the list stays as it is.
func Follow(ctx context.Context, server *mcp.Server, wb Workbench, offered []agenttools.Tool, pick agenttools.Pick, every time.Duration) {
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
// should the workbench list it; tools not picked are left out before (agenttools.Pick.Offered). It answers
// what is offered now.
func Sync(server *mcp.Server, wb Workbench, offered, tools []agenttools.Tool) []agenttools.Tool {
	tools = agenttools.Own(tools)
	listed := make(map[string]bool, len(tools))
	for _, tool := range tools {
		listed[tool.Name] = true
	}
	was := make(map[string]agenttools.Tool, len(offered))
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
	var changed []agenttools.Tool
	for _, tool := range tools {
		if old, ok := was[tool.Name]; !ok || !same(old, tool) {
			changed = append(changed, tool)
		}
	}
	Register(server, wb, changed)
	return tools
}

func same(a, b agenttools.Tool) bool {
	left, errA := json.Marshal(a)
	right, errB := json.Marshal(b)
	return errA == nil && errB == nil && string(left) == string(right)
}

func handler(do func(context.Context, json.RawMessage) (agenttools.Answer, error)) mcp.ToolHandler {
	return func(ctx context.Context, req *mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		args := json.RawMessage("{}")
		if len(req.Params.Arguments) > 0 && string(req.Params.Arguments) != "null" {
			args = req.Params.Arguments
		}
		answer, err := do(ctx, args)
		if err != nil {
			// A refusal is the tool's answer, said so a model can act on it, not a protocol error.
			return &mcp.CallToolResult{IsError: true, Content: []mcp.Content{&mcp.TextContent{Text: err.Error()}}}, nil
		}
		return Result(answer)
	}
}

// Result is a tool's answer as MCP carries it: the picture, if any, then the words a model reads
// (the result itself when the tool gave none), with the result as the structured content.
func Result(answer agenttools.Answer) (*mcp.CallToolResult, error) {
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
