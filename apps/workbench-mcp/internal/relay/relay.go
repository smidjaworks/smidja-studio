// Package relay offers the workbench's agent tools to an MCP client: each tool is the one the
// workbench lists (GET /agent/tools), and each call is forwarded to it unchanged (POST
// /agent/tools/{name}). The tools are the workbench's (docs/spec/agent-tools.md); nothing here
// knows a board, so a tool added there reaches an agent without rebuilding this.
//
// When the workbench is not running at start, the tools are listed from tools.json, a copy of the
// workbench's list embedded at build (test.sh, `task mcp:tools`), so an agent still sees them; a
// call then says the workbench is not running. Once the workbench answers, its own list replaces
// the embedded one and the client is told the list changed.
package relay

import (
	"context"
	_ "embed"
	"encoding/base64"
	"encoding/json"
	"fmt"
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

// Embedded answers the tools as they were when this was built.
func Embedded() ([]Tool, error) {
	var listed struct {
		Tools []Tool `json:"tools"`
	}
	if err := json.Unmarshal(embedded, &listed); err != nil {
		return nil, fmt.Errorf("tools.json: %w", err)
	}
	return listed.Tools, nil
}

// Register adds each tool to server, its calls forwarded to wb. A tool of a name already added is
// replaced.
func Register(server *mcp.Server, wb Workbench, tools []Tool) {
	for _, tool := range tools {
		server.AddTool(&mcp.Tool{
			Name:         tool.Name,
			Description:  tool.Description,
			InputSchema:  tool.InputSchema,
			OutputSchema: tool.OutputSchema,
			Annotations:  tool.Annotations,
		}, forward(wb, tool.Name))
	}
}

// Follow asks the workbench for its tools every so often until it answers, then registers them
// and stops.
func Follow(ctx context.Context, server *mcp.Server, wb Workbench, every time.Duration) {
	ticker := time.NewTicker(every)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			if tools, err := wb.Tools(ctx); err == nil {
				Register(server, wb, tools)
				return
			}
		}
	}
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
