// Command workbench-mcp serves Smidja Studio's agent tools over stdio, relayed to the running
// workbench, which runs them (README.md, docs/spec/agent-tools.md).
//
//	workbench-mcp [--url http://127.0.0.1:31288] [--tools board,tags]
//
// Without --url (or WORKBENCH_URL) it finds the desktop app by its lock, at every call. Without
// --tools (or WORKBENCH_MCP_TOOLS) it offers every tool; with it, the tools of the groups named.
package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/api"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/find"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/relay"
)

// Version is the server's version, as it names itself to a client.
const Version = "1.0.0"

func main() {
	url := flag.String("url", "", "the workbench's address (default: WORKBENCH_URL, else the running desktop app)")
	picked := flag.String("tools", os.Getenv("WORKBENCH_MCP_TOOLS"), "the groups of tools to offer, apart by commas: board, catalog, tags, recipes, renders (default: WORKBENCH_MCP_TOOLS, else every tool)")
	version := flag.Bool("version", false, "print the version and exit")
	flag.Parse()
	if *version {
		fmt.Println("workbench-mcp", Version)
		return
	}
	// stdout is the protocol's; anything said goes to stderr.
	log.SetOutput(os.Stderr)
	// Ctrl+C, and SIGTERM, which a client or the system ends a server with on Linux.
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	client := api.New(func(ctx context.Context) (string, error) { return find.Base(ctx, *url) })
	server := mcp.NewServer(&mcp.Implementation{Name: "workbench-mcp", Title: "Smidja Studio boards", Version: Version}, nil)
	// The workbench's own list when it answers now; else the one built in. Either way it is asked
	// again every few seconds, so a tool added or removed there is added or removed here.
	asking, cancel := context.WithTimeout(ctx, 5*time.Second)
	tools, err := client.Tools(asking)
	cancel()
	if err != nil {
		if tools, err = relay.Embedded(); err != nil {
			log.Fatal(err)
		}
	}
	pick, err := relay.ParsePick(*picked, relay.Groups(tools))
	if err != nil {
		log.Fatal(err)
	}
	tools = pick.Offered(tools)
	relay.Register(server, client, tools)
	go relay.Follow(ctx, server, client, tools, pick, 5*time.Second)
	if err := server.Run(ctx, &mcp.StdioTransport{}); err != nil && ctx.Err() == nil {
		log.Fatal(err)
	}
}
