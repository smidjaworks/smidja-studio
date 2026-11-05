// Command workbench-mcp serves Smidja Studio's boards as MCP tools over stdio, as a client of the
// running workbench (README.md).
//
//	workbench-mcp [--url http://127.0.0.1:31288]
//
// Without --url (or WORKBENCH_URL) it finds the desktop app by its lock, at every call.
package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"os"
	"os/signal"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/api"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/board"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/find"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/tools"
)

// Version is the server's version, as it names itself to a client.
const Version = "1.0.0"

func main() {
	url := flag.String("url", "", "the workbench's address (default: WORKBENCH_URL, else the running desktop app)")
	version := flag.Bool("version", false, "print the version and exit")
	flag.Parse()
	if *version {
		fmt.Println("workbench-mcp", Version)
		return
	}
	// stdout is the protocol's; anything said goes to stderr.
	log.SetOutput(os.Stderr)
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()
	client := api.New(func(ctx context.Context) (string, error) { return find.Base(ctx, *url) })
	server := mcp.NewServer(&mcp.Implementation{Name: "workbench-mcp", Title: "Smidja Studio boards", Version: Version}, nil)
	tools.Register(server, board.New(client))
	if err := server.Run(ctx, &mcp.StdioTransport{}); err != nil && ctx.Err() == nil {
		log.Fatal(err)
	}
}
