// Command smidjactl works in the running Smidja Studio from a terminal: every tool an agent has
// there is a command (docs/spec/ctl.md).
//
//	smidjactl [--url http://127.0.0.1:31288] [--game <id>] generate --prompt "a fox" --wait
//
// The workbench and its game are found as workbench-mcp finds them (internal/find).
package main

import (
	"context"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/api"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/ctl"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/find"
)

// Version is smidjactl's version, the app's (scripts/release.py).
const Version = "1.0.0"

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	code := ctl.Run(ctx, ctl.Terminal{
		In: os.Stdin, Out: os.Stdout, Err: os.Stderr,
		Version:  Version,
		Every:    2 * time.Second,
		Patience: 30 * time.Second,
		Reach: func(url, game string) ctl.Workbench {
			return api.New(
				api.Terminal,
				find.NewSession(url, game, find.ByFlag).At,
				func(ctx context.Context) (string, error) { return find.Base(ctx, url) },
			)
		},
		Games: func(ctx context.Context, url, game string) (find.Games, error) {
			return find.NewSession(url, game, find.ByFlag).List(ctx)
		},
	}, os.Args[1:])
	stop()
	os.Exit(code)
}
