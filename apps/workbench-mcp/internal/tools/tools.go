// Package tools registers workbench-mcp's tools on an MCP server. Each tool's name, words and
// schemas are the contract's (schemas/workbench-mcp), handed to the SDK as they are; the SDK
// checks a call's arguments against that schema before a handler sees them, so the handlers take
// the generated types as given.
package tools

import (
	"context"
	"fmt"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/picture"
)

// Board is what the tools need of the boards (board.Service).
type Board interface {
	ListBoards(context.Context, contract.ListBoardsInput) (contract.BoardsAnswer, error)
	ReadBoard(context.Context, contract.ReadBoardInput) (contract.BoardText, error)
	NewBoard(context.Context, contract.NewBoardInput) (contract.NewBoardAnswer, error)
	AddNote(context.Context, contract.AddNoteInput) (contract.Added, error)
	AddSwatch(context.Context, contract.AddSwatchInput) (contract.Added, error)
	AddPicture(context.Context, contract.AddPictureInput) (contract.Added, error)
	AddDrawing(context.Context, contract.AddDrawingInput) (contract.Added, error)
	AddGroup(context.Context, contract.AddGroupInput) (contract.Added, error)
	EditNote(context.Context, contract.EditNoteInput) (contract.Changed, error)
	Relate(context.Context, contract.RelateInput) (contract.Added, error)
	MoveIntoGroup(context.Context, contract.MoveIntoGroupInput) (contract.Changed, error)
	Remove(context.Context, contract.RemoveInput) (contract.Changed, error)
	ViewPicture(context.Context, contract.ViewPictureInput) (contract.PictureSeen, picture.Fitted, error)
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

// add registers do as the contract's tool name; its answer is the tool's structured result.
func add[In, Out any](server *mcp.Server, name string, do func(context.Context, In) (Out, error)) {
	mcp.AddTool(server, fromContract(name),
		func(ctx context.Context, _ *mcp.CallToolRequest, in In) (*mcp.CallToolResult, Out, error) {
			out, err := do(ctx, in)
			return nil, out, err
		})
}

// Register adds every tool to server, answered by board.
func Register(server *mcp.Server, board Board) {
	add(server, "list_boards", board.ListBoards)
	// The board as text is what a model reads; the structured answer carries it too.
	mcp.AddTool(server, fromContract("read_board"),
		func(ctx context.Context, _ *mcp.CallToolRequest, in contract.ReadBoardInput) (*mcp.CallToolResult, contract.BoardText, error) {
			out, err := board.ReadBoard(ctx, in)
			if err != nil {
				return nil, out, err
			}
			return &mcp.CallToolResult{Content: []mcp.Content{&mcp.TextContent{Text: out.Text}}}, out, nil
		})
	add(server, "new_board", board.NewBoard)
	add(server, "add_note", board.AddNote)
	add(server, "add_swatch", board.AddSwatch)
	add(server, "add_picture", board.AddPicture)
	add(server, "add_drawing", board.AddDrawing)
	add(server, "add_group", board.AddGroup)
	add(server, "edit_note", board.EditNote)
	add(server, "relate", board.Relate)
	add(server, "move_into_group", board.MoveIntoGroup)
	add(server, "remove", board.Remove)
	// The picture itself is what a model looks at; what it is comes beside it.
	mcp.AddTool(server, fromContract("view_picture"),
		func(ctx context.Context, _ *mcp.CallToolRequest, in contract.ViewPictureInput) (*mcp.CallToolResult, contract.PictureSeen, error) {
			seen, image, err := board.ViewPicture(ctx, in)
			if err != nil {
				return nil, seen, err
			}
			about := fmt.Sprintf("picture %s %q, %d×%d", seen.Id, seen.Name, seen.Width, seen.Height)
			return &mcp.CallToolResult{Content: []mcp.Content{
				&mcp.ImageContent{Data: image.Data, MIMEType: image.MIME},
				&mcp.TextContent{Text: about},
			}}, seen, nil
		})
}
