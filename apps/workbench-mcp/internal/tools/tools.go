// Package tools registers workbench-mcp's tools on an MCP server. Each tool's name, words and
// schemas are the contract's (schemas/workbench-mcp); the SDK checks a call's arguments against
// that schema before the handler sees them, so the handlers take the generated types as given.
package tools

import (
	"context"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
)

// Board is what the tools need of the workbench's boards.
type Board interface {
	AddNote(ctx context.Context, in contract.AddNoteInput) (contract.AddNoteOutput, error)
}

// fromContract is the SDK's tool for the contract's tool of that name.
func fromContract(name string) *mcp.Tool {
	tool := contract.Named(name)
	return &mcp.Tool{
		Name:         tool.Name,
		Description:  tool.Description,
		InputSchema:  tool.InputSchema,
		OutputSchema: tool.OutputSchema,
	}
}

// Register adds every tool to server, answered by board.
func Register(server *mcp.Server, board Board) {
	mcp.AddTool(server, fromContract("add_note"),
		func(ctx context.Context, _ *mcp.CallToolRequest, in contract.AddNoteInput) (*mcp.CallToolResult, contract.AddNoteOutput, error) {
			out, err := board.AddNote(ctx, in)
			return nil, out, err
		})
}
