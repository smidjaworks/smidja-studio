// Command workbench-mcp serves Smidja Studio's agent tools over stdio, relayed to the running
// workbench, which runs them (README.md, docs/spec/agent-tools.md).
//
//	workbench-mcp [--url http://127.0.0.1:31288] [--game <id>] [--tools board,tags]
//
// Without --url (or WORKBENCH_URL) it finds the desktop app by its lock, at every call. Without
// --game (or WORKBENCH_GAME) it relays to the one game the desktop app shows in a window at the
// first call, refusing when it shows several, and stays with it until the agent chooses another
// (find.Session, relay.RegisterGames). Without --tools (or WORKBENCH_MCP_TOOLS) it offers every
// tool; with it, the tools of the groups named, and the two that choose the game.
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

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/api"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/find"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/relay"
)

// Version is the server's version, as it names itself to a client.
const Version = "1.0.0"

func main() {
	url := flag.String("url", "", "the workbench's address (default: WORKBENCH_URL, else the running desktop app)")
	game := flag.String("game", "", "the one game to relay to, by its id (default: WORKBENCH_GAME, else the game open in a Smidja Studio window, or the one the agent chooses)")
	picked := flag.String("tools", os.Getenv("WORKBENCH_MCP_TOOLS"), "the groups of tools to offer, apart by commas: board, catalog, tags, recipes, renders, sprites, voices, library, files (default: WORKBENCH_MCP_TOOLS, else every tool)")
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
	session := find.NewSession(*url, *game, find.ByTool)
	client := relay.InGame(api.New(
		api.Agent(),
		session.At,
		func(ctx context.Context) (string, error) { return find.Base(ctx, *url) },
	), session)
	server := mcp.NewServer(&mcp.Implementation{Name: "workbench-mcp", Title: "Smidja Studio boards", Version: Version}, &mcp.ServerOptions{
		// Said even when no tool is offered yet (a picked group the running workbench is too old
		// for), so a client listens for the ones that come.
		Capabilities: &mcp.ServerCapabilities{Logging: &mcp.LoggingCapabilities{}, Tools: &mcp.ToolCapabilities{ListChanged: true}},
	})
	// The workbench's own list when it answers now; else the one built in. Either way it is asked
	// again every few seconds, so a tool added or removed there is added or removed here.
	asking, cancel := context.WithTimeout(ctx, 5*time.Second)
	tools, err := client.Tools(asking)
	cancel()
	if err != nil {
		if tools, err = agenttools.Embedded(); err != nil {
			log.Fatal(err)
		}
	}
	known, err := agenttools.Known(tools)
	if err != nil {
		log.Fatal(err)
	}
	pick, err := agenttools.ParsePick(*picked, known)
	if err != nil {
		log.Fatal(err)
	}
	tools = pick.Offered(tools)
	relay.Register(server, client, tools)
	own, err := agenttools.Relay()
	if err == nil {
		err = relay.RegisterGames(server, session, own)
	}
	if err != nil {
		log.Fatal(err)
	}
	go relay.Follow(ctx, server, client, tools, pick, 5*time.Second)
	if err := server.Run(ctx, &mcp.StdioTransport{}); err != nil && ctx.Err() == nil {
		log.Fatal(err)
	}
}
